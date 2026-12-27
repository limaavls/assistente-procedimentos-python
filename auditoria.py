from sqlalchemy import select
from sqlalchemy.orm import Session

from modelos import (
    Empresa,
    RegistroAuditoria,
    Usuario,
)


EVENTOS_VALIDOS = {
    "login",
    "logout",
    "consulta",
    "consulta_sem_evidencia",
    "erro_consulta",
    "configuracao_alterada",
    "automacao_executada",
}


class ErroAuditoria(ValueError):
    """Erro controlado da auditoria corporativa."""


def validar_evento(
    evento: str,
) -> str:
    if (
        not isinstance(
            evento,
            str,
        )
        or not evento.strip()
    ):
        raise ErroAuditoria(
            "Evento de auditoria inválido."
        )

    evento = (
        evento.strip()
        .casefold()
    )

    if evento not in EVENTOS_VALIDOS:
        raise ErroAuditoria(
            "Evento de auditoria não permitido."
        )

    return evento


def registrar_evento(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None,
    evento: str,
    pergunta: str | None = None,
    modo_busca: str | None = None,
    status_resposta: str | None = None,
    consultou_ia: bool | None = None,
    detalhes: str | None = None,
) -> RegistroAuditoria:
    """
    Registra um evento corporativo.

    Nunca recebe:
    - senha;
    - Client Secret;
    - token OIDC;
    - GEMINI_API_KEY.
    """
    evento = validar_evento(
        evento
    )

    empresa = sessao.get(
        Empresa,
        empresa_id,
    )

    if empresa is None:
        raise ErroAuditoria(
            "Empresa não encontrada."
        )

    if usuario_id is not None:
        usuario = sessao.get(
            Usuario,
            usuario_id,
        )

        if usuario is None:
            raise ErroAuditoria(
                "Usuário não encontrado."
            )

        if (
            usuario.empresa_id
            != empresa_id
        ):
            raise ErroAuditoria(
                "Usuário não pertence à empresa informada."
            )

    registro = RegistroAuditoria(
        empresa_id=empresa_id,
        usuario_id=usuario_id,
        evento=evento,
        pergunta=(
            pergunta.strip()
            if (
                isinstance(
                    pergunta,
                    str,
                )
                and pergunta.strip()
            )
            else None
        ),
        modo_busca=(
            modo_busca.strip()
            if (
                isinstance(
                    modo_busca,
                    str,
                )
                and modo_busca.strip()
            )
            else None
        ),
        status_resposta=(
            status_resposta.strip()
            if (
                isinstance(
                    status_resposta,
                    str,
                )
                and status_resposta.strip()
            )
            else None
        ),
        consultou_ia=(
            consultou_ia
        ),
        detalhes=(
            detalhes.strip()
            if (
                isinstance(
                    detalhes,
                    str,
                )
                and detalhes.strip()
            )
            else None
        ),
    )

    sessao.add(
        registro
    )

    sessao.flush()

    return registro


def registrar_consulta(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str,
    pergunta: str,
    modo_busca: str,
    status_resposta: str,
    consultou_ia: bool,
) -> RegistroAuditoria:
    evento = (
        "consulta_sem_evidencia"
        if (
            status_resposta
            == "sem_evidencia"
        )
        else "consulta"
    )

    return registrar_evento(
        sessao,
        empresa_id=empresa_id,
        usuario_id=usuario_id,
        evento=evento,
        pergunta=pergunta,
        modo_busca=modo_busca,
        status_resposta=(
            status_resposta
        ),
        consultou_ia=(
            consultou_ia
        ),
    )


def registrar_erro_consulta(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str,
    pergunta: str,
    modo_busca: str,
    detalhes: str,
) -> RegistroAuditoria:
    return registrar_evento(
        sessao,
        empresa_id=empresa_id,
        usuario_id=usuario_id,
        evento="erro_consulta",
        pergunta=pergunta,
        modo_busca=modo_busca,
        detalhes=detalhes,
    )


def listar_auditoria_empresa(
    sessao: Session,
    *,
    empresa_id: str,
    limite: int = 100,
) -> tuple[
    RegistroAuditoria,
    ...
]:
    if (
        not isinstance(
            limite,
            int,
        )
        or limite < 1
        or limite > 1000
    ):
        raise ErroAuditoria(
            "Limite de auditoria inválido."
        )

    empresa = sessao.get(
        Empresa,
        empresa_id,
    )

    if empresa is None:
        raise ErroAuditoria(
            "Empresa não encontrada."
        )

    registros = (
        sessao.scalars(
            select(
                RegistroAuditoria
            )
            .where(
                RegistroAuditoria.empresa_id
                == empresa_id
            )
            .order_by(
                RegistroAuditoria.criado_em_utc.desc()
            )
            .limit(
                limite
            )
        )
        .all()
    )

    return tuple(
        registros
    )