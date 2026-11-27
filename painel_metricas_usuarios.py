import logging

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

import banco
import metricas_usuarios as muser
import metricas_utilizacao_ia as mu

from metricas_corporativas import (
    calcular_percentual,
)

from periodos_metricas import (
    PeriodoMetricas,
)


LOGGER = logging.getLogger(__name__)

FUSO_BRASIL = timezone(
    timedelta(hours=-3)
)

LIMITE_RANKING = 10

OPCOES_SITUACAO = (
    "Todos",
    "Ativos",
    "Inativos",
)

ROTULOS_PERFIS = {
    "administrador": "Administrador",
    "gestor": "Gestor",
    "colaborador": "Colaborador",
}


def formatar_inteiro(valor: int) -> str:

    return f"{valor:,}".replace(",", ".")


def formatar_percentual(valor: float) -> str:

    return f"{valor:.2f}%".replace(".", ",")


def formatar_perfil(perfil: str) -> str:

    return ROTULOS_PERFIS.get(
        perfil,
        perfil,
    )


def formatar_ultima_atividade(
    valor: str | None,
) -> str:
    """
    Converte a última atividade registrada
    em UTC para o horário de Brasília.
    """

    if valor is None:

        return "Sem atividade"

    try:

        data = datetime.fromisoformat(
            valor
        )

        if data.tzinfo is None:

            data = data.replace(
                tzinfo=timezone.utc
            )

        return data.astimezone(
            FUSO_BRASIL
        ).strftime(
            "%d/%m/%Y às %H:%M"
        )

    except (ValueError, TypeError):

        return "Data indisponível"


def carregar_metricas_usuarios(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> list[dict]:
    """
    Carrega os indicadores de todos os
    usuários vinculados à empresa.

    Inclui usuários ativos, inativos
    e sem consultas no período.
    """

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        metricas = (
            muser.gerar_metricas_usuarios(
                sessao,
                empresa_id=empresa_id,
                somente_ativos=False,
                periodo=periodo,
            )
        )

        return (
            muser.metricas_usuarios_para_tabela(
                metricas
            )
        )


def carregar_utilizacao_usuario(
    fabrica,
    *,
    empresa_id: str,
    usuario_id: str,
    periodo: PeriodoMetricas,
) -> dict:
    """
    Carrega o consumo individual de IA.

    A consulta acontece somente quando
    um usuário é selecionado.
    """

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        metricas = (
            mu.gerar_metricas_utilizacao_ia(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                periodo=periodo,
            )
        )

        return (
            mu.metricas_utilizacao_para_dicionario(
                metricas
            )
        )


def resumir_metricas_usuarios(
    usuarios: list[dict],
) -> dict:
    """
    Consolida a situação cadastral e a
    utilização dos usuários.

    A taxa de adoção considera somente
    usuários atualmente ativos.
    """

    total = len(usuarios)

    ativos = sum(
        1
        for usuario in usuarios
        if usuario["ativo"]
    )

    com_consultas = sum(
        1
        for usuario in usuarios
        if usuario["total_consultas"] > 0
    )

    ativos_com_consultas = sum(
        1
        for usuario in usuarios
        if (
            usuario["ativo"]
            and usuario["total_consultas"] > 0
        )
    )

    ativos_sem_consultas = (
        ativos - ativos_com_consultas
    )

    return {

        "total_usuarios": total,

        "usuarios_ativos": ativos,

        "usuarios_inativos": (
            total - ativos
        ),

        "usuarios_com_consultas": (
            com_consultas
        ),

        "usuarios_sem_consultas": (
            total - com_consultas
        ),

        "ativos_com_consultas": (
            ativos_com_consultas
        ),

        "ativos_sem_consultas": (
            ativos_sem_consultas
        ),

        "taxa_adocao": calcular_percentual(
            ativos_com_consultas,
            ativos,
        ),

        "total_consultas": sum(
            usuario["total_consultas"]
            for usuario in usuarios
        ),
    }


def filtrar_metricas_usuarios(
    usuarios: list[dict],
    *,
    perfil: str | None = None,
    situacao: str = "Todos",
    pesquisa: str = "",
) -> list[dict]:
    """
    Aplica filtros de apresentação sem
    modificar os dados originais.
    """

    if situacao not in OPCOES_SITUACAO:

        raise ValueError(
            "Situação de usuário inválida."
        )

    pesquisa = pesquisa.strip().casefold()

    resultado = []

    for usuario in usuarios:

        if (
            perfil is not None
            and usuario["perfil"] != perfil
        ):

            continue

        if (
            situacao == "Ativos"
            and not usuario["ativo"]
        ):

            continue

        if (
            situacao == "Inativos"
            and usuario["ativo"]
        ):

            continue

        if pesquisa:

            nome = (
                usuario["nome"].casefold()
            )

            email = (
                usuario["email"].casefold()
            )

            if (
                pesquisa not in nome
                and pesquisa not in email
            ):

                continue

        resultado.append(
            usuario
        )

    return resultado


def ordenar_usuarios_por_consultas(
    usuarios: list[dict],
) -> list[dict]:

    return sorted(

        usuarios,

        key=lambda usuario: (

            -usuario["total_consultas"],

            usuario["nome"].casefold(),

            usuario["usuario_id"],
        ),
    )


def gerar_ranking_usuarios(
    usuarios: list[dict],
    *,
    limite: int = LIMITE_RANKING,
) -> list[dict]:
    """
    Retorna os usuários com maior número
    de consultas no período selecionado.

    Usuários sem consultas não participam
    do ranking.
    """

    if (
        isinstance(limite, bool)
        or not isinstance(limite, int)
        or limite <= 0
    ):

        raise ValueError(
            "Limite do ranking inválido."
        )

    ordenados = (
        ordenar_usuarios_por_consultas(
            usuarios
        )
    )

    return [

        usuario

        for usuario in ordenados

        if usuario["total_consultas"] > 0

    ][:limite]


def gerar_tabela_usuarios(
    usuarios: list[dict],
) -> list[dict]:
    """
    Prepara os indicadores individuais
    para apresentação no Streamlit.
    """

    dados = []

    for usuario in (
        ordenar_usuarios_por_consultas(
            usuarios
        )
    ):

        dados.append({

            "Nome": usuario["nome"],

            "E-mail": usuario["email"],

            "Perfil": formatar_perfil(
                usuario["perfil"]
            ),

            "Situação": (
                "Ativo"
                if usuario["ativo"]
                else "Inativo"
            ),

            "Consultas": (
                usuario["total_consultas"]
            ),

            "Respondidas": (
                usuario["consultas_respondidas"]
            ),

            "Sem evidência": (
                usuario["consultas_sem_evidencia"]
            ),

            "Erros": (
                usuario["erros_consulta"]
            ),

            "Consultas com IA": (
                usuario["consultas_com_ia"]
            ),

            "Consultas sem IA": (
                usuario["consultas_sem_ia"]
            ),

            "Uso de IA desconhecido": (
                usuario[
                    "consultas_uso_ia_desconhecido"
                ]
            ),

            "Taxa de respostas completas": (
                formatar_percentual(
                    usuario["taxa_sucesso"]
                )
                if usuario["total_consultas"] > 0
                else "—"
            ),

            "Logins": usuario["total_logins"],

            "Logouts": usuario["total_logouts"],

            "Última atividade": (
                formatar_ultima_atividade(
                    usuario["ultima_atividade"]
                )
            ),
        })

    return dados


def renderizar_resumo_usuarios(
    usuarios: list[dict],
) -> None:

    resumo = resumir_metricas_usuarios(
        usuarios
    )

    st.markdown(
        "### Resumo dos usuários"
    )

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(
        "Usuários cadastrados",
        formatar_inteiro(
            resumo["total_usuarios"]
        ),
    )

    coluna_2.metric(
        "Cadastros ativos",
        formatar_inteiro(
            resumo["usuarios_ativos"]
        ),
    )

    coluna_3.metric(
        "Usuários com consultas",
        formatar_inteiro(
            resumo["usuarios_com_consultas"]
        ),
    )

    coluna_4.metric(
        "Taxa de adoção dos ativos",
        (
            formatar_percentual(
                resumo["taxa_adocao"]
            )
            if resumo["usuarios_ativos"] > 0
            else "—"
        ),
    )

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(
        "Cadastros inativos",
        formatar_inteiro(
            resumo["usuarios_inativos"]
        ),
    )

    coluna_2.metric(
        "Ativos com consultas",
        formatar_inteiro(
            resumo["ativos_com_consultas"]
        ),
    )

    coluna_3.metric(
        "Ativos sem consultas",
        formatar_inteiro(
            resumo["ativos_sem_consultas"]
        ),
    )

    coluna_4.metric(
        "Consultas atribuídas a usuários",
        formatar_inteiro(
            resumo["total_consultas"]
        ),
    )

    st.caption(
        "A taxa de adoção representa a proporção "
        "de usuários atualmente ativos que realizaram "
        "pelo menos uma consulta no período."
    )

    st.caption(
        "Consultas históricas de usuários excluídos "
        "podem aparecer nos totais da empresa, "
        "mas não nos indicadores individuais."
    )


def renderizar_filtros_usuarios(
    usuarios: list[dict],
    *,
    empresa_id: str,
) -> list[dict]:

    st.markdown(
        "### Filtros de usuários"
    )

    perfis = sorted({

        usuario["perfil"]

        for usuario in usuarios
    })

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    with coluna_1:

        perfil = st.selectbox(

            "Perfil",

            options=[None, *perfis],

            format_func=lambda item: (

                "Todos os perfis"

                if item is None

                else formatar_perfil(item)
            ),

            key=(
                f"metricas_usuarios_perfil_"
                f"{empresa_id}"
            ),
        )

    with coluna_2:

        situacao = st.selectbox(

            "Situação cadastral",

            options=OPCOES_SITUACAO,

            key=(
                f"metricas_usuarios_situacao_"
                f"{empresa_id}"
            ),
        )

    with coluna_3:

        pesquisa = st.text_input(

            "Pesquisar nome ou e-mail",

            key=(
                f"metricas_usuarios_pesquisa_"
                f"{empresa_id}"
            ),
        )

    return filtrar_metricas_usuarios(

        usuarios,

        perfil=perfil,

        situacao=situacao,

        pesquisa=pesquisa,
    )


def renderizar_ranking_usuarios(
    usuarios: list[dict],
) -> None:

    st.markdown(
        "### Usuários com mais consultas"
    )

    ranking = gerar_ranking_usuarios(
        usuarios
    )

    if not ranking:

        st.info(
            "Nenhum usuário dos filtros "
            "selecionados realizou consultas."
        )

        return

    dados = [

        {

            "Usuário": (
                f"{item['nome']} "
                f"({item['email']})"
            ),

            "Consultas": (
                item["total_consultas"]
            ),
        }

        for item in ranking
    ]

    tabela = pd.DataFrame(
        dados
    )

    st.bar_chart(

        tabela,

        x="Usuário",

        y="Consultas",

        horizontal=True,
    )

    st.caption(
        "Até 10 usuários com maior número de "
        "consultas, considerando os filtros aplicados."
    )


def renderizar_consumo_individual(
    fabrica,
    *,
    empresa_id: str,
    usuario_id: str,
    periodo: PeriodoMetricas,
) -> None:

    st.markdown(
        "#### Consumo individual de IA"
    )

    try:

        with st.spinner(
            "Carregando consumo individual..."
        ):

            utilizacao = (
                carregar_utilizacao_usuario(
                    fabrica,
                    empresa_id=empresa_id,
                    usuario_id=usuario_id,
                    periodo=periodo,
                )
            )

    except Exception as erro:

        LOGGER.warning(
            "Falha no consumo individual: %s.",
            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "o consumo individual de IA."
        )

        return

    total_chamadas = (
        utilizacao["total_chamadas"]
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(
        "Chamadas à IA",
        formatar_inteiro(
            total_chamadas
        ),
    )

    coluna_2.metric(
        "Chamadas bem-sucedidas",
        formatar_inteiro(
            utilizacao["chamadas_sucesso"]
        ),
    )

    coluna_3.metric(
        "Chamadas com erro",
        formatar_inteiro(
            utilizacao["chamadas_erro"]
        ),
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(
        "Tokens de entrada conhecidos",
        formatar_inteiro(
            utilizacao["tokens_entrada"]
        ),
    )

    coluna_2.metric(
        "Tokens de saída conhecidos",
        formatar_inteiro(
            utilizacao["tokens_saida"]
        ),
    )

    coluna_3.metric(
        "Total de tokens conhecidos",
        formatar_inteiro(
            utilizacao["tokens_total"]
        ),
    )

    chamadas_com_total = (
        utilizacao["chamadas_com_total_tokens"]
    )

    cobertura_total = calcular_percentual(
        chamadas_com_total,
        total_chamadas,
    )

    coluna_1, coluna_2 = st.columns(2)

    coluna_1.metric(
        "Chamadas com total de tokens",
        formatar_inteiro(
            chamadas_com_total
        ),
    )

    coluna_2.metric(
        "Cobertura do total de tokens",
        (
            formatar_percentual(
                cobertura_total
            )
            if total_chamadas > 0
            else "—"
        ),
    )

    if total_chamadas == 0:

        st.info(
            "Nenhuma chamada à IA registrada "
            "para este usuário no período."
        )

    elif chamadas_com_total < total_chamadas:

        st.warning(
            "Parte das chamadas não possui "
            "o total de tokens informado. "
            "O consumo conhecido pode ser "
            "inferior ao consumo efetivo."
        )

    st.caption(
        "Os tokens são obtidos dos metadados "
        "registrados durante as chamadas à IA. "
        "Valores ausentes não são estimados."
    )


def renderizar_detalhes_usuario(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    usuarios: list[dict],
) -> None:

    st.markdown(
        "### Relatório individual"
    )

    if not usuarios:

        st.info(
            "Nenhum usuário disponível "
            "para análise individual."
        )

        return

    usuarios_por_id = {

        usuario["usuario_id"]: usuario

        for usuario in usuarios
    }

    def formatar_opcao(usuario_id):

        if usuario_id is None:

            return "Selecione um usuário"

        usuario = usuarios_por_id[
            usuario_id
        ]

        return (
            f"{usuario['nome']} "
            f"({usuario['email']})"
        )

    usuario_id = st.selectbox(

        "Usuário",

        options=[
            None,
            *usuarios_por_id.keys(),
        ],

        format_func=formatar_opcao,

        key=(
            f"metricas_usuario_individual_"
            f"{empresa_id}"
        ),
    )

    if usuario_id is None:

        st.info(
            "Selecione um usuário para "
            "visualizar seus indicadores."
        )

        return

    usuario = usuarios_por_id.get(
        usuario_id
    )

    if usuario is None:

        return

    st.markdown(
        "#### Identificação"
    )

    st.text(
        f"Nome: {usuario['nome']}"
    )

    st.text(
        f"E-mail: {usuario['email']}"
    )

    st.text(
        f"Perfil: "
        f"{formatar_perfil(usuario['perfil'])}"
    )

    situacao = (
        "Ativo"
        if usuario["ativo"]
        else "Inativo"
    )

    st.text(
        f"Situação cadastral: {situacao}"
    )

    st.caption(

        "Última atividade no período: "

        + formatar_ultima_atividade(
            usuario["ultima_atividade"]
        )
    )

    st.markdown(
        "#### Indicadores de consultas"
    )

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(
        "Total de consultas",
        formatar_inteiro(
            usuario["total_consultas"]
        ),
    )

    coluna_2.metric(
        "Respondidas",
        formatar_inteiro(
            usuario["consultas_respondidas"]
        ),
    )

    coluna_3.metric(
        "Sem evidência",
        formatar_inteiro(
            usuario["consultas_sem_evidencia"]
        ),
    )

    coluna_4.metric(
        "Erros",
        formatar_inteiro(
            usuario["erros_consulta"]
        ),
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(
        "Taxa de respostas completas",
        (
            formatar_percentual(
                usuario["taxa_sucesso"]
            )
            if usuario["total_consultas"] > 0
            else "—"
        ),
    )

    coluna_2.metric(
        "Logins",
        formatar_inteiro(
            usuario["total_logins"]
        ),
    )

    coluna_3.metric(
        "Logouts",
        formatar_inteiro(
            usuario["total_logouts"]
        ),
    )

    st.markdown(
        "#### Utilização da IA nas consultas"
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(
        "Consultas com IA",
        formatar_inteiro(
            usuario["consultas_com_ia"]
        ),
    )

    coluna_2.metric(
        "Consultas sem IA",
        formatar_inteiro(
            usuario["consultas_sem_ia"]
        ),
    )

    coluna_3.metric(
        "Uso de IA desconhecido",
        formatar_inteiro(
            usuario[
                "consultas_uso_ia_desconhecido"
            ]
        ),
    )

    st.divider()

    renderizar_consumo_individual(

        fabrica,

        empresa_id=empresa_id,

        usuario_id=usuario_id,

        periodo=periodo,
    )


def renderizar_metricas_usuarios(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> None:
    """
    Renderiza a seção de indicadores
    individuais do painel corporativo.

    A autorização administrativa deve ser
    validada antes da utilização.
    """

    st.subheader(
        "Indicadores por usuário"
    )

    try:

        with st.spinner(
            "Carregando indicadores dos usuários..."
        ):

            usuarios = (
                carregar_metricas_usuarios(
                    fabrica,
                    empresa_id=empresa_id,
                    periodo=periodo,
                )
            )

    except Exception as erro:

        LOGGER.warning(
            "Falha nas métricas de usuários: %s.",
            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "os indicadores dos usuários."
        )

        return

    renderizar_resumo_usuarios(
        usuarios
    )

    if not usuarios:

        st.info(
            "Nenhum usuário cadastrado "
            "nesta empresa."
        )

        return

    st.divider()

    filtrados = (
        renderizar_filtros_usuarios(
            usuarios,
            empresa_id=empresa_id,
        )
    )

    st.caption(
        f"{len(filtrados)} de "
        f"{len(usuarios)} usuário(s) "
        f"correspondem aos filtros."
    )

    if not filtrados:

        st.info(
            "Nenhum usuário encontrado "
            "com os filtros selecionados."
        )

        return

    renderizar_ranking_usuarios(
        filtrados
    )

    st.divider()

    st.markdown(
        "### Indicadores individuais consolidados"
    )

    dados = gerar_tabela_usuarios(
        filtrados
    )

    st.dataframe(

        dados,

        width="stretch",

        hide_index=True,
    )

    st.divider()

    renderizar_detalhes_usuario(

        fabrica,

        empresa_id=empresa_id,

        periodo=periodo,

        usuarios=filtrados,
    )