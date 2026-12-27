"""
Serviço das automações externas (etapa 10).

Camada sem framework: a futura API HTTP só traduz pedidos para estas
funções. O n8n nunca acessa o banco; usa um token por empresa, com
escopo mínimo e validade, e cada chamada fica na auditoria.
"""

import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

import auditoria
from controle_acesso import ErroAcesso
from modelos import Documento, TokenAutomacao, Usuario, VersaoDocumento

ESCOPO_REVISOES = "revisoes:ler"
ESCOPO_RASCUNHOS = "rascunhos:criar"
ESCOPOS_VALIDOS = frozenset({ESCOPO_REVISOES, ESCOPO_RASCUNHOS})

PREFIXO_TOKEN = "pop_"
VALIDADE_MAXIMA = timedelta(days=365)


class ErroAutomacao(PermissionError):
    """Chamada de automação recusada. A mensagem nunca diz o motivo exato."""


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _hash(token: str) -> str:
    # Token de 256 bits aleatórios: SHA-256 sem sal é suficiente.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _administrador(sessao: Session, usuario_id: str) -> Usuario:
    usuario = sessao.get(Usuario, usuario_id) if isinstance(usuario_id, str) else None
    if (
        usuario is None
        or not usuario.ativo
        or not usuario.empresa.ativa
        or usuario.perfil != "administrador"
    ):
        raise ErroAcesso("Acesso não autorizado.")
    return usuario


def emitir_token(
    sessao: Session,
    *,
    usuario_id: str,
    nome: str,
    escopos: set[str],
    validade: timedelta = timedelta(days=90),
) -> tuple[TokenAutomacao, str]:
    """Cria um token para a empresa do administrador. O valor em claro só sai aqui."""
    usuario = _administrador(sessao, usuario_id)
    nome = nome.strip() if isinstance(nome, str) else ""
    if not nome or len(nome) > 80:
        raise ValueError("Nome do token deve ter entre 1 e 80 caracteres.")
    escopos = set(escopos)
    if not escopos or not escopos <= ESCOPOS_VALIDOS:
        raise ValueError("Escopos inválidos.")
    if not timedelta(0) < validade <= VALIDADE_MAXIMA:
        raise ValueError("Validade deve ser de até 365 dias.")

    valor = PREFIXO_TOKEN + secrets.token_urlsafe(32)
    registro = TokenAutomacao(
        empresa_id=usuario.empresa_id,
        nome=nome,
        hash_sha256=_hash(valor),
        escopos=",".join(sorted(escopos)),
        expira_em_utc=_agora() + validade,
    )
    sessao.add(registro)
    sessao.flush()
    return registro, valor


def revogar_token(sessao: Session, *, usuario_id: str, token_id: str) -> None:
    usuario = _administrador(sessao, usuario_id)
    registro = sessao.get(TokenAutomacao, token_id) if isinstance(token_id, str) else None
    if registro is None or registro.empresa_id != usuario.empresa_id:
        raise ErroAcesso("Acesso não autorizado.")
    if registro.revogado_em_utc is None:
        registro.revogado_em_utc = _agora()
        sessao.flush()


def autenticar_token(sessao: Session, token: str, escopo: str) -> TokenAutomacao:
    """Token válido, não revogado, não expirado, com o escopo e de empresa ativa."""
    if not isinstance(token, str) or not token.startswith(PREFIXO_TOKEN) or len(token) > 200:
        raise ErroAutomacao("Token inválido.")
    registro = sessao.scalar(select(TokenAutomacao).where(TokenAutomacao.hash_sha256 == _hash(token)))
    agora = _agora()
    if (
        registro is None
        or registro.revogado_em_utc is not None
        or _utc(registro.expira_em_utc) <= agora
        or escopo not in registro.escopos.split(",")
        or not registro.empresa.ativa
    ):
        raise ErroAutomacao("Token inválido.")
    registro.ultimo_uso_em_utc = agora
    return registro


def _utc(valor: datetime) -> datetime:
    # SQLite devolve datas sem fuso; tudo aqui é gravado em UTC.
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


def listar_revisoes_vencidas(sessao: Session, *, token: str, hoje: date) -> list[dict]:
    """Versões vigentes da empresa do token com revisão prevista antes de hoje.

    Só metadados: nunca o texto do documento.
    """
    registro = autenticar_token(sessao, token, ESCOPO_REVISOES)
    consulta = (
        select(Documento, VersaoDocumento)
        .join(VersaoDocumento, VersaoDocumento.documento_id == Documento.id)
        .where(
            Documento.empresa_id == registro.empresa_id,
            Documento.ativo.is_(True),
            VersaoDocumento.status == "vigente",
            VersaoDocumento.data_revisao_prevista.is_not(None),
            VersaoDocumento.data_revisao_prevista < hoje,
        )
        .order_by(VersaoDocumento.data_revisao_prevista, Documento.codigo)
    )
    itens = [
        {
            "codigo": documento.codigo,
            "titulo": documento.titulo,
            "versao": versao.numero,
            "data_revisao_prevista": versao.data_revisao_prevista.isoformat(),
            "responsavel": versao.responsavel,
        }
        for documento, versao in sessao.execute(consulta).all()
    ]
    auditoria.registrar_evento(
        sessao,
        empresa_id=registro.empresa_id,
        usuario_id=None,
        evento="automacao_executada",
        detalhes=f"{registro.nome}: revisões vencidas, {len(itens)} item(ns)",
    )
    return itens


def listar_tokens(sessao: Session, *, usuario_id: str) -> list[dict]:
    """Tokens da empresa do administrador, sem hash nem valor."""
    usuario = _administrador(sessao, usuario_id)
    agora = _agora()
    registros = sessao.scalars(
        select(TokenAutomacao)
        .where(TokenAutomacao.empresa_id == usuario.empresa_id)
        .order_by(TokenAutomacao.criado_em_utc.desc())
    ).all()
    return [
        {
            "id": r.id,
            "nome": r.nome,
            "escopos": r.escopos.split(","),
            "expira_em_utc": _utc(r.expira_em_utc),
            "ultimo_uso_em_utc": _utc(r.ultimo_uso_em_utc) if r.ultimo_uso_em_utc else None,
            "ativo": r.revogado_em_utc is None and _utc(r.expira_em_utc) > agora,
        }
        for r in registros
    ]
