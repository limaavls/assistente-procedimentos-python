import logging

import pandas as pd
import streamlit as st

import banco
import metricas_desempenho_ia as md
import metricas_modelos_ia as mm

from periodos_metricas import PeriodoMetricas


LOGGER = logging.getLogger(__name__)

META_MINIMA_SEGUNDOS = 0.1
META_MAXIMA_SEGUNDOS = 300.0
META_PADRAO_SEGUNDOS = 5.0

ROTULOS_SITUACAO = {
    "sem_chamadas": "Sem chamadas",
    "indisponivel": "Indisponível",
    "parcial": "Parcial",
    "disponivel": "Disponível",
}


def formatar_inteiro(valor: int) -> str:

    return f"{valor:,}".replace(",", ".")


def formatar_percentual(valor: float) -> str:

    return f"{valor:.2f}%".replace(".", ",")


def formatar_duracao(
    valor_ms: float | None,
) -> str:
    """
    Formata a duração em segundos.

    Informações indisponíveis não são
    interpretadas como duração zero.
    """

    if valor_ms is None:

        return "—"

    return (
        f"{valor_ms / 1000:.3f}"
        .replace(".", ",")
        + " s"
    )


def carregar_modelos_desempenho(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> list[dict]:

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        modelos = (
            mm.gerar_metricas_modelos_ia(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
            )
        )

        return mm.metricas_modelos_para_tabela(
            modelos
        )


def carregar_metricas_desempenho(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    provedor: str | None = None,
    modelo: str | None = None,
    meta_ms: float = md.META_PADRAO_MS,
) -> md.MetricasDesempenhoIA:

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        return md.gerar_metricas_desempenho_ia(
            sessao,
            empresa_id=empresa_id,
            periodo=periodo,
            provedor=provedor,
            modelo=modelo,
            meta_ms=meta_ms,
        )


def selecionar_filtros_desempenho(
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

            options=[None, *provedores],

            format_func=lambda item: (

                "Todos os provedores"

                if item is None

                else item
            ),

            key=(
                f"desempenho_provedor_"
                f"{empresa_id}"
            ),
        )

    nomes_modelos = sorted({

        item["modelo"]

        for item in modelos

        if (
            provedor is None
            or item["provedor"] == provedor
        )
    })

    with coluna_2:

        modelo = st.selectbox(

            "Modelo de IA",

            options=[None, *nomes_modelos],

            format_func=lambda item: (

                "Todos os modelos"

                if item is None

                else item
            ),

            key=(
                f"desempenho_modelo_"
                f"{empresa_id}_{provedor}"
            ),
        )

    return provedor, modelo


def selecionar_meta_desempenho(
    empresa_id: str,
) -> float:
    """
    Recebe a meta em segundos e retorna
    o valor correspondente em milissegundos.
    """

    meta_segundos = st.number_input(

        "Meta de duração da chamada (segundos)",

        min_value=META_MINIMA_SEGUNDOS,

        max_value=META_MAXIMA_SEGUNDOS,

        value=META_PADRAO_SEGUNDOS,

        step=0.1,

        format="%.2f",

        key=f"desempenho_meta_{empresa_id}",
    )

    st.caption(
        "A meta é uma referência interna de "
        "desempenho, não uma garantia contratual."
    )

    return md.validar_meta_desempenho(
        meta_segundos * 1000
    )


def renderizar_resumo_desempenho(
    metricas: md.MetricasDesempenhoIA,
) -> None:

    st.markdown(
        "### Resumo de desempenho"
    )

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(

        "Tempo médio",

        formatar_duracao(
            metricas.duracao_media_ms
        ),
    )

    coluna_2.metric(

        "Percentil P95",

        formatar_duracao(
            metricas.p95_ms
        ),
    )

    coluna_3.metric(

        "Menor duração",

        formatar_duracao(
            metricas.duracao_minima_ms
        ),
    )

    coluna_4.metric(

        "Maior duração",

        formatar_duracao(
            metricas.duracao_maxima_ms
        ),
    )

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(

        "Total de chamadas",

        formatar_inteiro(
            metricas.total_chamadas
        ),
    )

    coluna_2.metric(

        "Chamadas bem-sucedidas",

        formatar_inteiro(
            metricas.chamadas_sucesso
        ),
    )

    coluna_3.metric(

        "Chamadas com erro",

        formatar_inteiro(
            metricas.chamadas_erro
        ),
    )

    coluna_4.metric(

        "Taxa de sucesso da API",

        (

            formatar_percentual(
                metricas.taxa_sucesso
            )

            if metricas.total_chamadas > 0

            else "—"
        ),
    )

    st.caption(
        "Os tempos representam a duração das "
        "operações monitoradas no SDK da IA, "
        "não o tempo completo da interação "
        "com o usuário."
    )

    if metricas.total_chamadas == 0:

        st.info(
            "Nenhuma chamada registrada "
            "no período selecionado."
        )

    elif metricas.chamadas_duracao_valida == 0:

        st.warning(
            "Não existem durações válidas "
            "para calcular os indicadores."
        )

    elif metricas.chamadas_duracao_invalida > 0:

        st.warning(
            "Existem registros com duração "
            "inválida. Esses registros foram "
            "excluídos dos cálculos estatísticos."
        )


def gerar_tabela_percentis(
    metricas: md.MetricasDesempenhoIA,
) -> list[dict]:

    percentis = (

        ("P50", metricas.p50_ms),

        ("P90", metricas.p90_ms),

        ("P95", metricas.p95_ms),

        ("P99", metricas.p99_ms),
    )

    return [

        {

            "Percentil": nome,

            "Duração (ms)": valor,

            "Duração (s)": (

                valor / 1000

                if valor is not None

                else None
            ),

            "Dentro da meta": (

                valor <= metricas.meta_ms

                if valor is not None

                else None
            ),
        }

        for nome, valor in percentis
    ]


def renderizar_percentis(
    metricas: md.MetricasDesempenhoIA,
) -> None:

    st.markdown(
        "### Percentis de desempenho"
    )

    if metricas.chamadas_duracao_valida == 0:

        st.info(
            "Não existem durações válidas "
            "para calcular os percentis."
        )

        return

    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )

    coluna_1.metric(

        "P50",

        formatar_duracao(
            metricas.p50_ms
        ),
    )

    coluna_2.metric(

        "P90",

        formatar_duracao(
            metricas.p90_ms
        ),
    )

    coluna_3.metric(

        "P95",

        formatar_duracao(
            metricas.p95_ms
        ),
    )

    coluna_4.metric(

        "P99",

        formatar_duracao(
            metricas.p99_ms
        ),
    )

    dados = gerar_tabela_percentis(
        metricas
    )

    grafico = [

        {

            "Percentil": item["Percentil"],

            "Duração (s)": item["Duração (s)"],
        }

        for item in dados

        if item["Duração (s)"] is not None
    ]

    if grafico:

        st.bar_chart(

            pd.DataFrame(grafico),

            x="Percentil",

            y="Duração (s)",
        )

    st.dataframe(

        dados,

        width="stretch",

        hide_index=True,
    )

    st.caption(
        "Os percentis utilizam o método "
        "nearest rank, sem interpolação. "
        "O P95 indica uma duração atingida "
        "ou não ultrapassada por pelo menos "
        "95% das chamadas válidas."
    )

    if metricas.chamadas_duracao_valida < 100:

        st.caption(
            "A quantidade de registros é "
            "inferior a 100. Interprete os "
            "percentis mais elevados com cautela."
        )


def renderizar_cobertura_duracoes(
    metricas: md.MetricasDesempenhoIA,
) -> None:

    st.markdown(
        "### Cobertura das durações"
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(

        "Durações válidas",

        formatar_inteiro(
            metricas.chamadas_duracao_valida
        ),
    )

    coluna_2.metric(

        "Durações inválidas",

        formatar_inteiro(
            metricas.chamadas_duracao_invalida
        ),
    )

    coluna_3.metric(

        "Cobertura de duração",

        (

            formatar_percentual(
                metricas.cobertura_duracao
            )

            if metricas.total_chamadas > 0

            else "—"
        ),
    )

    if metricas.total_chamadas > 0:

        st.progress(

            metricas.cobertura_duracao / 100,

            text=(

                "Cobertura das durações: "

                + formatar_percentual(
                    metricas.cobertura_duracao
                )
            ),
        )

    st.caption(

        "Situação dos indicadores: "

        + ROTULOS_SITUACAO.get(

            metricas.situacao,

            metricas.situacao,
        )
    )


def renderizar_meta_desempenho(
    metricas: md.MetricasDesempenhoIA,
) -> None:

    st.markdown(
        "### Cumprimento da meta de desempenho"
    )

    st.caption(

        "Meta selecionada: "

        + formatar_duracao(
            metricas.meta_ms
        )
    )

    coluna_1, coluna_2, coluna_3 = (
        st.columns(3)
    )

    coluna_1.metric(

        "Chamadas dentro da meta",

        formatar_inteiro(
            metricas.chamadas_dentro_meta
        ),
    )

    coluna_2.metric(

        "Chamadas acima da meta",

        formatar_inteiro(
            metricas.chamadas_acima_meta
        ),
    )

    coluna_3.metric(

        "Percentual dentro da meta",

        (

            formatar_percentual(
                metricas.percentual_dentro_meta
            )

            if metricas.chamadas_duracao_valida > 0

            else "—"
        ),
    )

    if metricas.chamadas_duracao_valida == 0:

        st.info(
            "Não existem durações válidas "
            "para avaliar o cumprimento da meta."
        )

        return

    st.progress(

        metricas.percentual_dentro_meta / 100,

        text=(

            formatar_percentual(
                metricas.percentual_dentro_meta
            )

            + " das chamadas dentro da meta"
        ),
    )

    dados = [

        {

            "Classificação": "Dentro da meta",

            "Chamadas": (
                metricas.chamadas_dentro_meta
            ),
        },

        {

            "Classificação": "Acima da meta",

            "Chamadas": (
                metricas.chamadas_acima_meta
            ),
        },
    ]

    st.bar_chart(

        pd.DataFrame(dados),

        x="Classificação",

        y="Chamadas",
    )

    st.caption(
        "O percentual considera somente chamadas "
        "com duração válida, incluindo chamadas "
        "bem-sucedidas e chamadas com erro. "
        "Uma chamada exatamente na meta é "
        "considerada dentro da meta."
    )


def renderizar_comparacao_sucesso_erro(
    metricas: md.MetricasDesempenhoIA,
) -> None:

    st.markdown(
        "### Desempenho por resultado da chamada"
    )

    coluna_1, coluna_2 = st.columns(2)

    coluna_1.metric(

        "Tempo médio das chamadas bem-sucedidas",

        formatar_duracao(
            metricas.duracao_media_sucesso_ms
        ),
    )

    coluna_2.metric(

        "Tempo médio das chamadas com erro",

        formatar_duracao(
            metricas.duracao_media_erro_ms
        ),
    )

    valores = (

        (
            "Sucesso",
            metricas.duracao_media_sucesso_ms,
        ),

        (
            "Erro",
            metricas.duracao_media_erro_ms,
        ),
    )

    dados = [

        {

            "Resultado": nome,

            "Tempo médio (s)": valor / 1000,
        }

        for nome, valor in valores

        if valor is not None
    ]

    if dados:

        st.bar_chart(

            pd.DataFrame(dados),

            x="Resultado",

            y="Tempo médio (s)",
        )

    else:

        st.info(
            "Não existem durações válidas "
            "para realizar a comparação."
        )

    st.caption(
        "Uma chamada com erro pode apresentar "
        "duração menor por ter sido interrompida "
        "antes de gerar uma resposta."
    )


def carregar_desempenho_por_modelo(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    modelos: list[dict],
    provedor: str | None = None,
    modelo: str | None = None,
    meta_ms: float = md.META_PADRAO_MS,
) -> list[md.MetricasDesempenhoIA]:

    selecionados = sorted({

        (item["provedor"], item["modelo"])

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
    })

    resultado = []

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        for provedor_item, modelo_item in selecionados:

            metricas = (
                md.gerar_metricas_desempenho_ia(

                    sessao,

                    empresa_id=empresa_id,

                    periodo=periodo,

                    provedor=provedor_item,

                    modelo=modelo_item,

                    meta_ms=meta_ms,
                )
            )

            resultado.append(
                metricas
            )

    return resultado


def ordenar_desempenho_modelos(
    modelos: list[md.MetricasDesempenhoIA],
) -> list[md.MetricasDesempenhoIA]:
    """
    Ordena por P95 crescente.

    Modelos sem duração disponível
    aparecem ao final.
    """

    return sorted(

        modelos,

        key=lambda item: (

            item.p95_ms is None,

            (
                item.p95_ms
                if item.p95_ms is not None
                else 0
            ),

            item.provedor or "",

            item.modelo or "",
        ),
    )


def gerar_tabela_desempenho_modelos(
    modelos: list[md.MetricasDesempenhoIA],
) -> list[dict]:

    dados = []

    for item in ordenar_desempenho_modelos(
        modelos
    ):

        dados.append({

            "Provedor": item.provedor,

            "Modelo": item.modelo,

            "Chamadas": item.total_chamadas,

            "Sucessos": item.chamadas_sucesso,

            "Erros": item.chamadas_erro,

            "Durações válidas": (
                item.chamadas_duracao_valida
            ),

            "Durações inválidas": (
                item.chamadas_duracao_invalida
            ),

            "Taxa de sucesso (%)": (

                item.taxa_sucesso

                if item.total_chamadas > 0

                else None
            ),

            "Tempo médio (s)": (
                item.duracao_media_segundos
            ),

            "P50 (s)": (
                md.milissegundos_para_segundos(
                    item.p50_ms
                )
            ),

            "P90 (s)": (
                md.milissegundos_para_segundos(
                    item.p90_ms
                )
            ),

            "P95 (s)": (
                item.p95_segundos
            ),

            "P99 (s)": (
                md.milissegundos_para_segundos(
                    item.p99_ms
                )
            ),

            "Menor duração (s)": (
                md.milissegundos_para_segundos(
                    item.duracao_minima_ms
                )
            ),

            "Maior duração (s)": (
                md.milissegundos_para_segundos(
                    item.duracao_maxima_ms
                )
            ),

            "Dentro da meta (%)": (

                item.percentual_dentro_meta

                if item.chamadas_duracao_valida > 0

                else None
            ),

            "Cobertura de duração (%)": (

                item.cobertura_duracao

                if item.total_chamadas > 0

                else None
            ),

            "Situação": (
                ROTULOS_SITUACAO.get(
                    item.situacao,
                    item.situacao,
                )
            ),
        })

    return dados


def verificar_consistencia_desempenho_modelos(
    metricas: md.MetricasDesempenhoIA,
    modelos: list[md.MetricasDesempenhoIA],
) -> bool:
    """
    Compara os contadores consolidados.

    Percentis não podem ser somados ou
    calculados pela média dos percentis
    individuais de cada modelo.
    """

    campos = (

        "total_chamadas",

        "chamadas_sucesso",

        "chamadas_erro",

        "chamadas_duracao_valida",

        "chamadas_duracao_invalida",

        "chamadas_dentro_meta",

        "chamadas_acima_meta",
    )

    chaves = set()

    for item in modelos:

        if item.empresa_id != metricas.empresa_id:

            return False

        if item.usuario_id != metricas.usuario_id:

            return False

        if item.periodo != metricas.periodo:

            return False

        if item.meta_ms != metricas.meta_ms:

            return False

        if (
            metricas.provedor is not None
            and item.provedor != metricas.provedor
        ):

            return False

        if (
            metricas.modelo is not None
            and item.modelo != metricas.modelo
        ):

            return False

        chave = (
            item.provedor,
            item.modelo,
        )

        if chave in chaves:

            return False

        chaves.add(chave)

    for campo in campos:

        total = sum(

            getattr(item, campo)

            for item in modelos
        )

        if total != getattr(metricas, campo):

            return False

    return True


def renderizar_desempenho_por_modelo(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    modelos: list[dict],
    metricas: md.MetricasDesempenhoIA,
) -> None:

    st.markdown(
        "### Comparação de desempenho por modelo"
    )

    if metricas.total_chamadas == 0:

        st.info(
            "Nenhum modelo possui chamadas "
            "para os filtros selecionados."
        )

        return

    exibir = st.checkbox(

        "Carregar desempenho individual dos modelos",

        value=False,

        key=(
            f"desempenho_detalhar_modelos_"
            f"{empresa_id}"
        ),
    )

    if not exibir:

        st.caption(
            "O detalhamento é carregado sob demanda "
            "para reduzir o processamento."
        )

        return

    try:

        with st.spinner(
            "Calculando desempenho por modelo..."
        ):

            resultados = (
                carregar_desempenho_por_modelo(

                    fabrica,

                    empresa_id=empresa_id,

                    periodo=periodo,

                    modelos=modelos,

                    provedor=metricas.provedor,

                    modelo=metricas.modelo,

                    meta_ms=metricas.meta_ms,
                )
            )

    except Exception as erro:

        LOGGER.warning(

            "Falha no desempenho por modelo: %s.",

            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "o desempenho dos modelos."
        )

        return

    consistente = (
        verificar_consistencia_desempenho_modelos(
            metricas,
            resultados,
        )
    )

    if not consistente:

        st.warning(
            "Os indicadores apresentam divergências. "
            "Os registros podem ter sido atualizados "
            "durante o carregamento. "
            "Atualize o painel."
        )

        return

    dados = gerar_tabela_desempenho_modelos(
        resultados
    )

    st.dataframe(

        dados,

        width="stretch",

        hide_index=True,
    )

    grafico = [

        {

            "Modelo": (
                f"{item.provedor} / {item.modelo}"
            ),

            "P95 (s)": item.p95_ms / 1000,
        }

        for item in (
            ordenar_desempenho_modelos(
                resultados
            )
        )

        if item.p95_ms is not None
    ]

    if grafico:

        st.bar_chart(

            pd.DataFrame(grafico),

            x="Modelo",

            y="P95 (s)",

            horizontal=True,
        )

    else:

        st.info(
            "Não existem percentis disponíveis "
            "para comparar os modelos."
        )

    st.caption(
        "A tabela é ordenada pelo P95 crescente. "
        "Modelos com menor P95 apresentam "
        "menor duração nesse indicador."
    )

    st.caption(
        "Compare também a quantidade de chamadas, "
        "a taxa de erros e as características "
        "das consultas antes de concluir que "
        "um modelo possui desempenho superior."
    )


def renderizar_metricas_desempenho(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> None:
    """
    Renderiza o painel de desempenho da IA.

    A autorização administrativa deve ser
    validada antes da utilização.

    Uso restrito ao ambiente local enquanto
    os controles administrativos não forem
    implementados.
    """

    st.subheader(
        "Desempenho da inteligência artificial"
    )

    st.caption(
        "Indicadores de latência, estabilidade "
        "e cumprimento das metas de duração."
    )

    try:

        modelos = carregar_modelos_desempenho(

            fabrica,

            empresa_id=empresa_id,

            periodo=periodo,
        )

    except Exception as erro:

        LOGGER.warning(

            "Falha nos modelos de desempenho: %s.",

            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "os modelos disponíveis."
        )

        return

    provedor, modelo = (
        selecionar_filtros_desempenho(

            modelos,

            empresa_id=empresa_id,
        )
    )

    try:

        meta_ms = selecionar_meta_desempenho(
            empresa_id
        )

    except md.ErroMetricasDesempenhoIA:

        st.error(
            "Informe uma meta de desempenho válida."
        )

        return

    st.divider()

    try:

        with st.spinner(
            "Carregando indicadores de desempenho..."
        ):

            metricas = carregar_metricas_desempenho(

                fabrica,

                empresa_id=empresa_id,

                periodo=periodo,

                provedor=provedor,

                modelo=modelo,

                meta_ms=meta_ms,
            )

    except Exception as erro:

        LOGGER.warning(

            "Falha nas métricas de desempenho: %s.",

            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "os indicadores de desempenho."
        )

        return

    renderizar_resumo_desempenho(
        metricas
    )

    st.divider()

    renderizar_percentis(
        metricas
    )

    st.divider()

    renderizar_cobertura_duracoes(
        metricas
    )

    st.divider()

    renderizar_meta_desempenho(
        metricas
    )

    st.divider()

    renderizar_comparacao_sucesso_erro(
        metricas
    )

    st.divider()

    renderizar_desempenho_por_modelo(

        fabrica,

        empresa_id=empresa_id,

        periodo=periodo,

        modelos=modelos,

        metricas=metricas,
    )

    st.caption(
        "Os indicadores utilizam registros "
        "persistidos de monitoramento. "
        "Nenhuma nova chamada à inteligência "
        "artificial é necessária para "
        "visualizar este painel."
    )