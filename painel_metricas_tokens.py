import logging

import pandas as pd
import streamlit as st

import banco
import metricas_utilizacao_ia as mu
import metricas_modelos_ia as mm
import cobertura_tokens_ia as ct

from metricas_corporativas import (
    calcular_percentual,
)

from periodos_metricas import (
    PeriodoMetricas,
)


LOGGER = logging.getLogger(__name__)


ROTULOS_TOKENS = {
    "tokens_entrada": "Entrada",
    "tokens_saida": "Saída",
    "tokens_total": "Total",
    "tokens_pensamento": "Pensamento",
    "tokens_cache": "Cache",
}


ROTULOS_COBERTURA = {
    "sem_chamadas": "Sem chamadas",
    "indisponivel": "Indisponível",
    "completa": "Completa",
    "parcial": "Parcial",
}


LIMITE_RANKING_MODELOS = 10


def formatar_inteiro(valor: int) -> str:

    return f"{valor:,}".replace(",", ".")


def formatar_decimal(
    valor: float | None,
) -> str:

    if valor is None:

        return "—"

    texto = f"{valor:,.2f}"

    return (
        texto.replace(",", "#")
        .replace(".", ",")
        .replace("#", ".")
    )


def formatar_percentual(
    valor: float,
) -> str:

    return f"{valor:.2f}%".replace(".", ",")


def formatar_tokens_conhecidos(
    categoria: dict,
) -> str:
    """
    Diferencia tokens desconhecidos
    de tokens efetivamente iguais a zero.
    """

    if not categoria["possui_dados"]:

        return "—"

    return formatar_inteiro(
        categoria["tokens_conhecidos"]
    )


def carregar_metricas_tokens(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> dict:
    """
    Carrega utilização geral, indicadores por
    modelo e cobertura das categorias de tokens.

    Não realiza chamadas à inteligência artificial.
    """

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        utilizacao = (
            mu.gerar_metricas_utilizacao_ia(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
            )
        )

        modelos = (
            mm.gerar_metricas_modelos_ia(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
            )
        )

        cobertura = (
            ct.gerar_cobertura_tokens_ia(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
            )
        )

        return {

            "utilizacao": (
                mu.metricas_utilizacao_para_dicionario(
                    utilizacao
                )
            ),

            "modelos": (
                mm.metricas_modelos_para_tabela(
                    modelos
                )
            ),

            "cobertura": (
                ct.cobertura_tokens_para_dicionario(
                    cobertura
                )
            ),
        }


def carregar_cobertura_filtrada(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    provedor: str | None = None,
    modelo: str | None = None,
) -> dict:
    """
    Carrega a cobertura dos metadados
    para um provedor ou modelo específico.
    """

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        cobertura = (
            ct.gerar_cobertura_tokens_ia(
                sessao,
                empresa_id=empresa_id,
                provedor=provedor,
                modelo=modelo,
                periodo=periodo,
            )
        )

        return (
            ct.cobertura_tokens_para_dicionario(
                cobertura
            )
        )


def obter_categoria(
    cobertura: dict,
    categoria: str,
) -> dict:

    for item in cobertura["categorias"]:

        if item["categoria"] == categoria:

            return item

    raise ValueError(
        "Categoria de tokens não encontrada."
    )


def filtrar_modelos(
    modelos: list[dict],
    *,
    provedor: str | None = None,
    modelo: str | None = None,
) -> list[dict]:

    return [

        item

        for item in modelos

        if (

            (
                provedor is None
                or item["provedor"] == provedor
            )

            and

            (
                modelo is None
                or item["modelo"] == modelo
            )
        )
    ]


def ordenar_modelos(
    modelos: list[dict],
) -> list[dict]:

    return sorted(

        modelos,

        key=lambda item: (

            -item["total_chamadas"],

            item["provedor"],

            item["modelo"],
        ),
    )


def gerar_ranking_modelos(
    modelos: list[dict],
    *,
    limite: int = LIMITE_RANKING_MODELOS,
) -> list[dict]:

    if (

        isinstance(limite, bool)

        or not isinstance(limite, int)

        or limite <= 0
    ):

        raise ValueError(
            "Limite de ranking inválido."
        )

    return [

        item

        for item in ordenar_modelos(
            modelos
        )

        if item["total_chamadas"] > 0

    ][:limite]


def resumir_modelos(
    modelos: list[dict],
) -> dict:
    """
    Consolida os modelos selecionados.

    A média de tokens considera somente
    chamadas com total de tokens conhecido.
    """

    campos = (

        "total_chamadas",

        "chamadas_sucesso",

        "chamadas_erro",

        "chamadas_com_metadados",

        "chamadas_sem_metadados",

        "chamadas_com_total_tokens",

        "tokens_entrada",

        "tokens_saida",

        "tokens_total",

        "tokens_pensamento",

        "tokens_cache",
    )

    resumo = {

        campo: sum(

            item[campo]

            for item in modelos
        )

        for campo in campos
    }

    total = resumo["total_chamadas"]

    chamadas_com_total = (
        resumo["chamadas_com_total_tokens"]
    )

    resumo["total_modelos"] = len({

        (item["provedor"], item["modelo"])

        for item in modelos
    })

    resumo["total_provedores"] = len({

        item["provedor"]

        for item in modelos
    })

    resumo["taxa_sucesso"] = (
        calcular_percentual(
            resumo["chamadas_sucesso"],
            total,
        )
    )

    resumo["taxa_erros"] = (
        calcular_percentual(
            resumo["chamadas_erro"],
            total,
        )
    )

    resumo["cobertura_metadados"] = (
        calcular_percentual(
            resumo["chamadas_com_metadados"],
            total,
        )
    )

    resumo["cobertura_total_tokens"] = (
        calcular_percentual(
            chamadas_com_total,
            total,
        )
    )

    resumo["media_tokens_por_chamada"] = (

        round(
            resumo["tokens_total"]
            / chamadas_com_total,
            2,
        )

        if chamadas_com_total > 0

        else None
    )

    return resumo


def gerar_tabela_cobertura(
    cobertura: dict,
) -> list[dict]:
    """
    Prepara os dados de cobertura para
    apresentação no painel.

    Valores ausentes são preservados.
    """

    dados = []

    for categoria in cobertura["categorias"]:

        identificador = (
            categoria["categoria"]
        )

        dados.append({

            "Categoria": ROTULOS_TOKENS.get(
                identificador,
                identificador,
            ),

            "Tokens conhecidos": (

                categoria["tokens_conhecidos"]

                if categoria["possui_dados"]

                else None
            ),

            "Chamadas com dados": (
                categoria["chamadas_com_dados"]
            ),

            "Chamadas sem dados": (
                categoria["chamadas_sem_dados"]
            ),

            "Cobertura (%)": (

                categoria["cobertura_percentual"]

                if categoria["total_chamadas"] > 0

                else None
            ),

            "Média de tokens conhecidos": (
                categoria["media_tokens_conhecidos"]
            ),

            "Situação": (
                ROTULOS_COBERTURA.get(
                    categoria["situacao"],
                    categoria["situacao"],
                )
            ),
        })

    return dados


def gerar_tabela_modelos(
    modelos: list[dict],
) -> list[dict]:
    """
    Preserva a participação de cada modelo
    em relação ao total da empresa.

    A filtragem não altera o denominador
    original dos percentuais.
    """

    dados = []

    for item in ordenar_modelos(
        modelos
    ):

        total_conhecido = (
            item["chamadas_com_total_tokens"] > 0
        )

        dados.append({

            "Provedor": item["provedor"],

            "Modelo": item["modelo"],

            "Chamadas": (
                item["total_chamadas"]
            ),

            "Sucessos": (
                item["chamadas_sucesso"]
            ),

            "Erros": (
                item["chamadas_erro"]
            ),

            "Taxa de sucesso (%)": (
                item["taxa_sucesso"]
            ),

            "Taxa de erros (%)": (
                item["taxa_erros"]
            ),

            "Total de tokens conhecidos": (

                item["tokens_total"]

                if total_conhecido

                else None
            ),

            "Média de tokens por chamada": (
                item["media_tokens_por_chamada"]
            ),

            "Cobertura de metadados (%)": (
                item["cobertura_metadados"]
            ),

            "Cobertura do total de tokens (%)": (
                item["cobertura_total_tokens"]
            ),

            "Participação nas chamadas da empresa (%)": (
                item["participacao_chamadas"]
            ),

            "Participação nos tokens conhecidos (%)": (

                item["participacao_tokens"]

                if total_conhecido

                else None
            ),
        })

    return dados


def renderizar_resumo_consumo(
    utilizacao: dict,
    cobertura: dict,
) -> None:

    st.markdown(
        "### Indicadores de consumo"
    )

    total_chamadas = (
        utilizacao["total_chamadas"]
    )

    categoria_total = obter_categoria(
        cobertura,
        "tokens_total",
    )

    categoria_entrada = obter_categoria(
        cobertura,
        "tokens_entrada",
    )

    categoria_saida = obter_categoria(
        cobertura,
        "tokens_saida",
    )

    categoria_pensamento = obter_categoria(
        cobertura,
        "tokens_pensamento",
    )

    categoria_cache = obter_categoria(
        cobertura,
        "tokens_cache",
    )

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(

        "Chamadas à IA",

        formatar_inteiro(
            total_chamadas
        ),
    )

    coluna_2.metric(

        "Total de tokens conhecidos",

        formatar_tokens_conhecidos(
            categoria_total
        ),
    )

    coluna_3.metric(

        "Tokens de entrada conhecidos",

        formatar_tokens_conhecidos(
            categoria_entrada
        ),
    )

    coluna_4.metric(

        "Tokens de saída conhecidos",

        formatar_tokens_conhecidos(
            categoria_saida
        ),
    )

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(

        "Tokens de pensamento",

        formatar_tokens_conhecidos(
            categoria_pensamento
        ),
    )

    coluna_2.metric(

        "Tokens de cache",

        formatar_tokens_conhecidos(
            categoria_cache
        ),
    )

    coluna_3.metric(

        "Média de tokens por chamada",

        formatar_decimal(
            utilizacao["media_tokens_por_chamada"]
        ),
    )

    coluna_4.metric(

        "Taxa de sucesso da API",

        (

            formatar_percentual(
                utilizacao["taxa_sucesso"]
            )

            if total_chamadas > 0

            else "—"
        ),
    )

    st.caption(
        "A média considera somente chamadas com "
        "total de tokens informado. O símbolo — "
        "representa informação indisponível."
    )

    if total_chamadas == 0:

        st.info(
            "Nenhuma chamada à IA registrada "
            "no período selecionado."
        )


def renderizar_grafico_tokens(
    cobertura: dict,
) -> None:

    st.markdown(
        "### Consumo conhecido por categoria"
    )

    categorias = [

        {

            "Categoria": ROTULOS_TOKENS.get(

                item["categoria"],

                item["categoria"],
            ),

            "Tokens": (
                item["tokens_conhecidos"]
            ),
        }

        for item in cobertura["categorias"]

        if (

            item["possui_dados"]

            and item["categoria"] != "tokens_total"
        )
    ]

    if not categorias:

        st.info(
            "Não existem categorias de tokens "
            "com consumo conhecido."
        )

        return

    st.bar_chart(

        pd.DataFrame(categorias),

        x="Categoria",

        y="Tokens",
    )

    st.caption(
        "As categorias não são necessariamente "
        "independentes. Tokens de cache podem "
        "estar incluídos nos tokens de entrada. "
        "Os valores não devem ser somados "
        "para recalcular o total de tokens."
    )


def renderizar_cobertura_metadados(
    utilizacao: dict,
    cobertura: dict,
) -> None:

    st.markdown(
        "### Cobertura dos metadados"
    )

    total = cobertura["total_chamadas"]

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(

        "Chamadas com algum metadado",

        formatar_inteiro(
            utilizacao["chamadas_com_metadados"]
        ),
    )

    coluna_2.metric(

        "Chamadas sem metadados",

        formatar_inteiro(
            utilizacao["chamadas_sem_metadados"]
        ),
    )

    coluna_3.metric(

        "Chamadas com todas as categorias",

        formatar_inteiro(
            cobertura["chamadas_com_todas_categorias"]
        ),
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(

        "Cobertura de algum metadado",

        (

            formatar_percentual(
                utilizacao["cobertura_metadados"]
            )

            if total > 0

            else "—"
        ),
    )

    coluna_2.metric(

        "Cobertura do total de tokens",

        (

            formatar_percentual(
                utilizacao["cobertura_total_tokens"]
            )

            if total > 0

            else "—"
        ),
    )

    coluna_3.metric(

        "Cobertura integral",

        (

            formatar_percentual(
                cobertura["cobertura_integral"]
            )

            if total > 0

            else "—"
        ),
    )

    if total > 0:

        for categoria in cobertura["categorias"]:

            rotulo = ROTULOS_TOKENS.get(

                categoria["categoria"],

                categoria["categoria"],
            )

            percentual = (
                categoria["cobertura_percentual"]
            )

            st.progress(

                min(
                    1.0,
                    max(
                        0.0,
                        percentual / 100,
                    ),
                ),

                text=(

                    f"{rotulo}: "

                    f"{formatar_percentual(percentual)}"

                    f" — "

                    f"{categoria['chamadas_com_dados']}"

                    f" de {total} chamadas"
                ),
            )

        if cobertura[
            "chamadas_com_categorias_ausentes"
        ] > 0:

            st.warning(
                "Existem chamadas com uma ou mais "
                "categorias de tokens não informadas. "
                "O consumo conhecido pode não representar "
                "todo o consumo efetivo."
            )

    dados = gerar_tabela_cobertura(
        cobertura
    )

    st.dataframe(

        dados,

        width="stretch",

        hide_index=True,
    )

    st.caption(
        "Zero tokens é um valor conhecido. "
        "Uma categoria não informada permanece "
        "indisponível. A ausência de uma categoria "
        "não implica necessariamente falha da API."
    )


def renderizar_ranking_modelos(
    modelos: list[dict],
) -> None:

    st.markdown(
        "### Modelos mais utilizados"
    )

    ranking = gerar_ranking_modelos(
        modelos
    )

    if not ranking:

        st.info(
            "Nenhum modelo utilizado "
            "no período selecionado."
        )

        return

    dados = [

        {

            "Modelo": (

                f"{item['provedor']} / "

                f"{item['modelo']}"
            ),

            "Chamadas": (
                item["total_chamadas"]
            ),
        }

        for item in ranking
    ]

    st.bar_chart(

        pd.DataFrame(dados),

        x="Modelo",

        y="Chamadas",

        horizontal=True,
    )

    st.caption(
        "Até 10 modelos com maior número de "
        "chamadas registradas."
    )


def renderizar_filtros_modelos(
    modelos: list[dict],
    *,
    empresa_id: str,
) -> tuple[str | None, str | None]:

    provedores = sorted({

        item["provedor"]

        for item in modelos
    })

    coluna_1, coluna_2 = st.columns(2)

    with coluna_1:

        provedor = st.selectbox(

            "Provedor",

            options=[
                None,
                *provedores,
            ],

            format_func=lambda item: (

                "Todos os provedores"

                if item is None

                else item
            ),

            key=(
                f"metricas_tokens_provedor_"
                f"{empresa_id}"
            ),
        )

    modelos_disponiveis = filtrar_modelos(

        modelos,

        provedor=provedor,
    )

    nomes_modelos = sorted({

        item["modelo"]

        for item in modelos_disponiveis
    })

    with coluna_2:

        modelo = st.selectbox(

            "Modelo de IA",

            options=[
                None,
                *nomes_modelos,
            ],

            format_func=lambda item: (

                "Todos os modelos"

                if item is None

                else item
            ),

            key=(
                f"metricas_tokens_modelo_"
                f"{empresa_id}_{provedor}"
            ),
        )

    return provedor, modelo


def renderizar_detalhes_modelos(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    modelos: list[dict],
    cobertura_geral: dict,
) -> None:

    st.markdown(
        "### Análise por provedor e modelo"
    )

    if not modelos:

        st.info(
            "Não existem modelos disponíveis "
            "para análise."
        )

        return

    provedor, modelo = (
        renderizar_filtros_modelos(

            modelos,

            empresa_id=empresa_id,
        )
    )

    filtrados = filtrar_modelos(

        modelos,

        provedor=provedor,

        modelo=modelo,
    )

    if not filtrados:

        st.info(
            "Nenhum modelo encontrado "
            "com os filtros selecionados."
        )

        return

    resumo = resumir_modelos(
        filtrados
    )

    coluna_1, coluna_2 = st.columns(2)

    coluna_1.metric(

        "Provedores selecionados",

        formatar_inteiro(
            resumo["total_provedores"]
        ),
    )

    coluna_2.metric(

        "Modelos selecionados",

        formatar_inteiro(
            resumo["total_modelos"]
        ),
    )

    if (
        provedor is None
        and modelo is None
    ):

        cobertura = cobertura_geral

    else:

        try:

            with st.spinner(
                "Carregando cobertura dos filtros..."
            ):

                cobertura = (
                    carregar_cobertura_filtrada(

                        fabrica,

                        empresa_id=empresa_id,

                        periodo=periodo,

                        provedor=provedor,

                        modelo=modelo,
                    )
                )

        except Exception as erro:

            LOGGER.warning(

                "Falha na cobertura filtrada: %s.",

                type(erro).__name__,
            )

            st.error(
                "Não foi possível carregar "
                "a cobertura dos modelos selecionados."
            )

            return

    if (

        cobertura["total_chamadas"]

        != resumo["total_chamadas"]
    ):

        st.warning(
            "Os registros podem ter sido atualizados "
            "durante o carregamento. Atualize o painel "
            "para consultar os indicadores novamente."
        )

        return

    renderizar_resumo_consumo(

        resumo,

        cobertura,
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(

        "Chamadas bem-sucedidas",

        formatar_inteiro(
            resumo["chamadas_sucesso"]
        ),
    )

    coluna_2.metric(

        "Chamadas com erro",

        formatar_inteiro(
            resumo["chamadas_erro"]
        ),
    )

    coluna_3.metric(

        "Taxa de erros",

        (

            formatar_percentual(
                resumo["taxa_erros"]
            )

            if resumo["total_chamadas"] > 0

            else "—"
        ),
    )

    st.divider()

    renderizar_cobertura_metadados(

        resumo,

        cobertura,
    )

    st.divider()

    st.markdown(
        "### Indicadores consolidados por modelo"
    )

    dados = gerar_tabela_modelos(
        filtrados
    )

    st.dataframe(

        dados,

        width="stretch",

        hide_index=True,
    )

    st.caption(
        "Os percentuais de participação nas chamadas "
        "e nos tokens conhecidos utilizam como referência "
        "o total da empresa no período selecionado."
    )


def verificar_consistencia_tokens(
    dados: dict,
) -> bool:
    """
    Verifica a consistência dos indicadores
    carregados por consultas independentes.
    """

    utilizacao = dados["utilizacao"]

    modelos = dados["modelos"]

    cobertura = dados["cobertura"]

    if (

        utilizacao["total_chamadas"]

        != cobertura["total_chamadas"]
    ):

        return False

    resumo = resumir_modelos(
        modelos
    )

    campos = (

        "total_chamadas",

        "chamadas_sucesso",

        "chamadas_erro",

        "chamadas_com_metadados",

        "chamadas_sem_metadados",

        "chamadas_com_total_tokens",

        "tokens_entrada",

        "tokens_saida",

        "tokens_total",

        "tokens_pensamento",

        "tokens_cache",
    )

    for campo in campos:

        if resumo[campo] != utilizacao[campo]:

            return False

    for categoria in ct.CATEGORIAS_TOKENS:

        item = obter_categoria(

            cobertura,

            categoria,
        )

        if (

            item["tokens_conhecidos"]

            != utilizacao[categoria]
        ):

            return False

    categoria_total = obter_categoria(

        cobertura,

        "tokens_total",
    )

    if (

        categoria_total["chamadas_com_dados"]

        != utilizacao["chamadas_com_total_tokens"]
    ):

        return False

    return True


def renderizar_metricas_tokens(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> None:
    """
    Renderiza o painel de consumo de IA.

    A autorização administrativa deve ser
    validada antes da utilização.

    Uso restrito ao ambiente local enquanto
    os controles administrativos não forem
    implementados.
    """

    st.subheader(
        "Consumo de tokens e modelos de IA"
    )

    try:

        with st.spinner(
            "Carregando indicadores de consumo..."
        ):

            dados = carregar_metricas_tokens(

                fabrica,

                empresa_id=empresa_id,

                periodo=periodo,
            )

        consistente = (
            verificar_consistencia_tokens(
                dados
            )
        )

    except Exception as erro:

        LOGGER.warning(

            "Falha nas métricas de tokens: %s.",

            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "os indicadores de consumo de IA."
        )

        return

    if not consistente:

        st.warning(
            "Os indicadores carregados apresentam "
            "divergências. Atualize o painel para "
            "consultar os dados novamente."
        )

        return

    utilizacao = dados["utilizacao"]

    modelos = dados["modelos"]

    cobertura = dados["cobertura"]

    st.caption(
        "Visão consolidada da empresa "
        "no período selecionado."
    )

    renderizar_resumo_consumo(

        utilizacao,

        cobertura,
    )

    st.divider()

    renderizar_grafico_tokens(
        cobertura
    )

    st.divider()

    renderizar_cobertura_metadados(

        utilizacao,

        cobertura,
    )

    if utilizacao["total_chamadas"] == 0:

        return

    st.divider()

    renderizar_ranking_modelos(
        modelos
    )

    st.divider()

    renderizar_detalhes_modelos(

        fabrica,

        empresa_id=empresa_id,

        periodo=periodo,

        modelos=modelos,

        cobertura_geral=cobertura,
    )