from datetime import datetime, timezone

import streamlit as st
from sqlalchemy import select
from sqlalchemy.orm import joinedload

import auditoria
import banco

from modelos import (
    Empresa,
    RegistroAuditoria,
    Usuario,
)


NOMES_EVENTOS = {
    "login": "Login",
    "logout": "Logout",
    "consulta": "Consulta",
    "consulta_sem_evidencia": "Consulta sem evidência",
    "configuracao_alterada": "Configuração alterada",
    "erro_consulta": "Erro de consulta",
}


def formatar_data_hora(
    valor: datetime | None,
) -> str:
    if valor is None:
        return "-"

    if valor.tzinfo is None:
        valor = valor.replace(
            tzinfo=timezone.utc
        )

    return valor.astimezone().strftime(
        "%d/%m/%Y %H:%M:%S"
    )


def nome_evento(
    evento: str,
) -> str:
    return NOMES_EVENTOS.get(
        evento,
        evento,
    )


def listar_empresas(
    sessao,
) -> tuple[
    Empresa,
    ...
]:
    empresas = (
        sessao.scalars(
            select(
                Empresa
            )
            .where(
                Empresa.ativa.is_(
                    True
                )
            )
            .order_by(
                Empresa.nome
            )
        )
        .all()
    )

    return tuple(
        empresas
    )


def listar_usuarios_empresa(
    sessao,
    *,
    empresa_id: str,
) -> tuple[
    Usuario,
    ...
]:
    usuarios = (
        sessao.scalars(
            select(
                Usuario
            )
            .where(
                Usuario.empresa_id
                == empresa_id
            )
            .order_by(
                Usuario.nome
            )
        )
        .all()
    )

    return tuple(
        usuarios
    )


def consultar_registros(
    sessao,
    *,
    empresa_id: str,
    evento: str | None = None,
    usuario_id: str | None = None,
    limite: int = 200,
) -> tuple[
    RegistroAuditoria,
    ...
]:
    if limite < 1 or limite > 1000:
        raise ValueError(
            "Limite inválido."
        )

    consulta = (
        select(
            RegistroAuditoria
        )
        .options(
            joinedload(
                RegistroAuditoria.usuario
            )
        )
        .where(
            RegistroAuditoria.empresa_id
            == empresa_id
        )
    )

    if evento:
        consulta = consulta.where(
            RegistroAuditoria.evento
            == evento
        )

    if usuario_id:
        consulta = consulta.where(
            RegistroAuditoria.usuario_id
            == usuario_id
        )

    consulta = (
        consulta
        .order_by(
            RegistroAuditoria.criado_em_utc.desc()
        )
        .limit(
            limite
        )
    )

    registros = (
        sessao.scalars(
            consulta
        )
        .unique()
        .all()
    )

    return tuple(
        registros
    )


def registros_para_tabela(
    registros,
) -> list[dict]:
    linhas = []

    for registro in registros:
        usuario_nome = "-"

        usuario_email = "-"

        if registro.usuario is not None:
            usuario_nome = (
                registro.usuario.nome
            )

            usuario_email = (
                registro.usuario.email
            )

        linhas.append(
            {
                "Data/Hora": (
                    formatar_data_hora(
                        registro.criado_em_utc
                    )
                ),
                "Evento": (
                    nome_evento(
                        registro.evento
                    )
                ),
                "Usuário": (
                    usuario_nome
                ),
                "E-mail": (
                    usuario_email
                ),
                "Modo": (
                    registro.modo_busca
                    or "-"
                ),
                "Status": (
                    registro.status_resposta
                    or "-"
                ),
                "Consultou IA": (
                    (
                        "Sim"
                        if registro.consultou_ia
                        else "Não"
                    )
                    if registro.consultou_ia
                    is not None
                    else "-"
                ),
                "Pergunta": (
                    registro.pergunta
                    or "-"
                ),
                "Detalhes": (
                    registro.detalhes
                    or "-"
                ),
            }
        )

    return linhas


def calcular_metricas(
    registros,
) -> dict[str, int]:
    total = len(
        registros
    )

    consultas = sum(
        1
        for registro
        in registros
        if registro.evento
        in {
            "consulta",
            "consulta_sem_evidencia",
        }
    )

    sem_evidencia = sum(
        1
        for registro
        in registros
        if registro.evento
        == "consulta_sem_evidencia"
    )

    erros = sum(
        1
        for registro
        in registros
        if registro.evento
        == "erro_consulta"
    )

    logins = sum(
        1
        for registro
        in registros
        if registro.evento
        == "login"
    )

    return {
        "total": total,
        "consultas": consultas,
        "sem_evidencia": sem_evidencia,
        "erros": erros,
        "logins": logins,
    }


def renderizar_painel_auditoria(
    fabrica,
) -> None:
    st.subheader(
        "Auditoria"
    )

    st.caption(
        "Rastreabilidade das atividades realizadas "
        "no assistente corporativo."
    )

    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        empresas = (
            listar_empresas(
                sessao
            )
        )

    if not empresas:
        st.info(
            "Nenhuma empresa ativa cadastrada."
        )

        return

    empresas_por_nome = {
        (
            f"{empresa.nome} "
            f"({empresa.slug})"
        ): empresa.id
        for empresa
        in empresas
    }

    empresa_nome = st.selectbox(
        "Empresa",
        options=list(
            empresas_por_nome.keys()
        ),
        key="auditoria_empresa",
    )

    empresa_id = (
        empresas_por_nome[
            empresa_nome
        ]
    )

    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        usuarios = (
            listar_usuarios_empresa(
                sessao,
                empresa_id=empresa_id,
            )
        )

    usuarios_por_nome = {
        "Todos os usuários": None,
    }

    for usuario in usuarios:
        rotulo = (
            f"{usuario.nome} "
            f"({usuario.email})"
        )

        usuarios_por_nome[
            rotulo
        ] = usuario.id

    coluna_1, coluna_2, coluna_3 = (
        st.columns(
            3
        )
    )

    with coluna_1:
        evento_rotulo = (
            st.selectbox(
                "Evento",
                options=[
                    "Todos",
                    "Login",
                    "Logout",
                    "Consulta",
                    "Consulta sem evidência",
                    "Erro de consulta",
                ],
                key=(
                    "auditoria_evento"
                ),
            )
        )

    evento_por_rotulo = {
        "Todos": None,
        "Login": "login",
        "Logout": "logout",
        "Consulta": "consulta",
        "Consulta sem evidência": (
            "consulta_sem_evidencia"
        ),
        "Erro de consulta": (
            "erro_consulta"
        ),
    }

    with coluna_2:
        usuario_rotulo = (
            st.selectbox(
                "Usuário",
                options=list(
                    usuarios_por_nome.keys()
                ),
                key=(
                    "auditoria_usuario"
                ),
            )
        )

    with coluna_3:
        limite = st.selectbox(
            "Quantidade",
            options=[
                50,
                100,
                200,
                500,
            ],
            index=2,
            key=(
                "auditoria_limite"
            ),
        )

    evento = evento_por_rotulo[
        evento_rotulo
    ]

    usuario_id = (
        usuarios_por_nome[
            usuario_rotulo
        ]
    )

    try:
        with banco.abrir_sessao(
            fabrica
        ) as sessao:
            registros = (
                consultar_registros(
                    sessao,
                    empresa_id=empresa_id,
                    evento=evento,
                    usuario_id=(
                        usuario_id
                    ),
                    limite=limite,
                )
            )

    except Exception as erro:
        st.error(
            "Não foi possível carregar "
            "a auditoria."
        )

        st.caption(
            f"{type(erro).__name__}: "
            f"{erro}"
        )

        return

    metricas = calcular_metricas(
        registros
    )

    m1, m2, m3, m4, m5 = (
        st.columns(
            5
        )
    )

    m1.metric(
        "Eventos",
        metricas[
            "total"
        ],
    )

    m2.metric(
        "Consultas",
        metricas[
            "consultas"
        ],
    )

    m3.metric(
        "Sem evidência",
        metricas[
            "sem_evidencia"
        ],
    )

    m4.metric(
        "Erros",
        metricas[
            "erros"
        ],
    )

    m5.metric(
        "Logins",
        metricas[
            "logins"
        ],
    )

    st.divider()

    if not registros:
        st.info(
            "Nenhum registro encontrado "
            "para os filtros selecionados."
        )

        return

    linhas = registros_para_tabela(
        registros
    )

    st.dataframe(
        linhas,
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        f"Exibindo {len(registros)} "
        "registro(s)."
    )


def main():
    st.set_page_config(
        page_title=(
            "Auditoria Corporativa"
        ),
        page_icon="📋",
        layout="wide",
    )

    database_url = (
        banco.carregar_database_url(
            obrigatoria=False
        )
    )

    if not database_url:
        st.error(
            "DATABASE_URL não configurada."
        )

        st.stop()

    engine = (
        banco.criar_engine_banco(
            database_url
        )
    )

    banco.criar_tabelas(
        engine
    )

    fabrica = (
        banco.criar_fabrica_sessoes(
            engine
        )
    )

    try:
        renderizar_painel_auditoria(
            fabrica
        )

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()