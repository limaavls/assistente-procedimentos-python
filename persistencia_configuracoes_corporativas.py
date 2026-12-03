"""
Leitura e gravação da configuração corporativa (subetapa 8.2).

A empresa é sempre derivada do usuário autenticado, nunca de um
empresa_id recebido da interface.
"""

from dataclasses import fields

from sqlalchemy.orm import Session

import auditoria
from configuracoes_corporativas import ConfiguracaoCorporativa
from logotipos_corporativos import processar_logotipo
from controle_acesso import ErroAcesso
from modelos import ConfiguracaoEmpresa, LogotipoEmpresa, Usuario

_CAMPOS = tuple(
    campo.name for campo in fields(ConfiguracaoCorporativa) if campo.name != "empresa_id"
)


def _usuario_autorizado(sessao: Session, usuario_id: str) -> Usuario:
    usuario = sessao.get(Usuario, usuario_id) if isinstance(usuario_id, str) else None
    # Mesma mensagem para todos os casos: não revela se o usuário existe.
    if usuario is None or not usuario.ativo or not usuario.empresa.ativa:
        raise ErroAcesso("Acesso não autorizado.")
    return usuario


def obter_configuracao(sessao: Session, *, usuario_id: str) -> ConfiguracaoCorporativa:
    """Configuração da empresa do usuário; sem registro, devolve o padrão."""
    usuario = _usuario_autorizado(sessao, usuario_id)
    registro = sessao.get(ConfiguracaoEmpresa, usuario.empresa_id)
    if registro is None:
        return ConfiguracaoCorporativa(
            empresa_id=usuario.empresa_id,
            nome_comercial=usuario.empresa.nome,
        )
    return ConfiguracaoCorporativa(
        empresa_id=registro.empresa_id,
        **{campo: getattr(registro, campo) for campo in _CAMPOS},
    )


def salvar_configuracao(
    sessao: Session,
    *,
    usuario_id: str,
    configuracao: ConfiguracaoCorporativa,
) -> ConfiguracaoCorporativa:
    """Grava a configuração. Exige administrador ativo da própria empresa."""
    if not isinstance(configuracao, ConfiguracaoCorporativa):
        raise TypeError("configuracao deve ser ConfiguracaoCorporativa.")

    usuario = _administrador_autorizado(sessao, usuario_id)
    if configuracao.empresa_id != usuario.empresa_id:
        raise ErroAcesso("Acesso não autorizado.")

    registro = sessao.get(ConfiguracaoEmpresa, usuario.empresa_id)
    if registro is None:
        registro = ConfiguracaoEmpresa(empresa_id=usuario.empresa_id)
        sessao.add(registro)

    alterados = [
        campo
        for campo in _CAMPOS
        if getattr(registro, campo) != getattr(configuracao, campo)
    ]
    for campo in alterados:
        setattr(registro, campo, getattr(configuracao, campo))
    sessao.flush()

    if alterados:
        # Só os nomes dos campos: os valores podem conter dados da empresa.
        auditoria.registrar_evento(
            sessao,
            empresa_id=usuario.empresa_id,
            usuario_id=usuario.id,
            evento="configuracao_alterada",
            detalhes="Campos alterados: " + ", ".join(alterados),
        )

    return configuracao


def _administrador_autorizado(sessao: Session, usuario_id: str) -> Usuario:
    usuario = _usuario_autorizado(sessao, usuario_id)
    if usuario.perfil != "administrador":
        raise ErroAcesso("Acesso não autorizado.")
    return usuario


def obter_logotipo(sessao: Session, *, usuario_id: str) -> bytes | None:
    """PNG do logotipo da empresa do usuário, ou None se não houver."""
    usuario = _usuario_autorizado(sessao, usuario_id)
    registro = sessao.get(LogotipoEmpresa, usuario.empresa_id)
    return registro.conteudo_png if registro is not None else None


def salvar_logotipo(sessao: Session, *, usuario_id: str, dados: bytes) -> None:
    """Valida, reprocessa e grava o logotipo. Exige administrador ativo."""
    usuario = _administrador_autorizado(sessao, usuario_id)
    logotipo = processar_logotipo(dados)

    registro = sessao.get(LogotipoEmpresa, usuario.empresa_id)
    if registro is not None and registro.sha256 == logotipo.sha256:
        return
    if registro is None:
        registro = LogotipoEmpresa(empresa_id=usuario.empresa_id)
        sessao.add(registro)
    registro.conteudo_png = logotipo.conteudo
    registro.largura = logotipo.largura
    registro.altura = logotipo.altura
    registro.sha256 = logotipo.sha256
    sessao.flush()

    auditoria.registrar_evento(
        sessao,
        empresa_id=usuario.empresa_id,
        usuario_id=usuario.id,
        evento="configuracao_alterada",
        detalhes=f"Logotipo alterado (sha256 {logotipo.sha256})",
    )


def remover_logotipo(sessao: Session, *, usuario_id: str) -> None:
    usuario = _administrador_autorizado(sessao, usuario_id)
    registro = sessao.get(LogotipoEmpresa, usuario.empresa_id)
    if registro is None:
        return
    sessao.delete(registro)
    sessao.flush()
    auditoria.registrar_evento(
        sessao,
        empresa_id=usuario.empresa_id,
        usuario_id=usuario.id,
        evento="configuracao_alterada",
        detalhes="Logotipo removido",
    )
