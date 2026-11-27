import logging

from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

import banco
import tarifas_ia as ti
import metricas_custos_ia as mc
import metricas_modelos_ia as mm
import conversao_monetaria_ia as cm

from periodos_metricas import PeriodoMetricas


LOGGER = logging.getLogger(__name__)

ROTULOS_SITUACAO = {
    "sem_chamadas": "Sem chamadas",
    "indeterminado": "Indeterminado",
    "parcial": "Parcial",
    "completo": "Completo",
}

ROTULOS_MOTIVOS = {
    "tarifa_nao_encontrada": (
        "Tarifa não encontrada"
    ),
    "dados_consumo_invalidos": (
        "Dados de consumo inválidos"
    ),
    "custo_entrada_indeterminado": (
        "Custo de entrada indeterminado"
    ),
    "custo_saida_indeterminado": (
        "Custo de saída indeterminado"
    ),
    "custo_pensamento_indeterminado": (
        "Custo de pensamento indeterminado"
    ),
    "custo_cache_indeterminado": (
        "Custo de cache indeterminado"
    ),
}


def formatar_inteiro(valor: int) -> str:

    return f"{valor:,}".replace(",", ".")


def formatar_percentual(valor: float) -> str:

    return f"{valor:.2f}%".replace(".", ",")


def formatar_usd(
    valor: Decimal | None,
    *,
    casas_decimais: int = 6,
) -> str:

    if valor is None:

        return "Indeterminado"

    return (
        f"US$ {valor:,.{casas_decimais}f}"
    )


def formatar_brl(
    valor: Decimal | None,
    *,
    casas_decimais: int = 6,
) -> str:

    return cm.formatar_valor_brl(
        valor,
        casas_decimais=casas_decimais,
    )


def carregar_modelos_financeiros(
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


def carregar_metricas_financeiras(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    provedor: str | None = None,
    modelo: str | None = None,
    data_referencia_tarifas: date | None = None,
) -> mc.MetricasCustosIA:

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        return mc.gerar_metricas_custos_ia(
            sessao,
            empresa_id=empresa_id,
            periodo=periodo,
            provedor=provedor,
            modelo=modelo,
            modalidade="standard",
            plano="pago",
            data_referencia_tarifas=(
                data_referencia_tarifas
            ),
        )


def selecionar_filtros_financeiros(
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
            key=f"custos_provedor_{empresa_id}",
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
            "Modelo",
            options=[None, *nomes_modelos],
            format_func=lambda item: (
                "Todos os modelos"
                if item is None
                else item
            ),
            key=(
                f"custos_modelo_"
                f"{empresa_id}_{provedor}"
            ),
        )

    return provedor, modelo


def selecionar_referencia_tarifaria(
    empresa_id: str,
) -> date | None:

    st.markdown(
        "### Referência tarifária"
    )

    simulacao = st.checkbox(
        "Simular custos com uma tarifa de referência",
        value=False,
        key=f"custos_simulacao_{empresa_id}",
    )

    if not simulacao:

        st.caption(
            "Será utilizada a tarifa vigente "
            "na data UTC de cada registro."
        )

        return None

    referencia = st.date_input(
        "Data de referência das tarifas",
        value=date.today(),
        key=f"custos_referencia_{empresa_id}",
    )

    st.warning(
        "Modo de simulação ativado. "
        "As tarifas serão selecionadas pela "
        "data de referência informada, "
        "independentemente da data original "
        "de cada chamada."
    )

    return referencia


def selecionar_cotacao(
    empresa_id: str,
) -> cm.CotacaoCambial | None:

    st.markdown(
        "### Conversão monetária"
    )

    habilitada = st.checkbox(
        "Converter estimativas para reais",
        value=False,
        key=f"custos_converter_brl_{empresa_id}",
    )

    if not habilitada:

        return None

    coluna_1, coluna_2 = st.columns(2)

    with coluna_1:

        valor = st.text_input(
            "Cotação em reais por dólar",
            value="",
            placeholder="Exemplo: 5,50",
            key=f"custos_cotacao_{empresa_id}",
        )

    with coluna_2:

        referencia = st.date_input(
            "Data da cotação",
            value=date.today(),
            key=f"custos_data_cotacao_{empresa_id}",
        )

    fonte = st.text_input(
        "Fonte da cotação",
        value="Informação manual",
        key=f"custos_fonte_cotacao_{empresa_id}",
    )

    if not valor.strip():

        st.info(
            "Informe uma cotação para visualizar "
            "os valores convertidos em reais."
        )

        return None

    try:

        cotacao = cm.CotacaoCambial(
            valor=valor.strip().replace(",", "."),
            data_referencia=referencia,
            fonte=fonte,
        )

    except ValueError:

        st.error(
            "Cotação inválida. Informe um valor "
            "numérico superior a zero, uma data "
            "e uma fonte válida."
        )

        return None

    st.caption(
        "Cotação informada manualmente. "
        "Não corresponde necessariamente ao "
        "câmbio efetivo do faturamento."
    )

    return cotacao


def renderizar_resumo_financeiro(
    metricas: mc.MetricasCustosIA,
    cotacao: cm.CotacaoCambial | None = None,
) -> None:

    st.markdown(
        "### Resumo financeiro"
    )

    coluna_1, coluna_2, coluna_3 = st.columns(3)

    coluna_1.metric(
        "Custo conhecido estimado (USD)",
        formatar_usd(
            metricas.custo_conhecido_usd
        ),
    )

    coluna_2.metric(
        "Custo total estimado (USD)",
        formatar_usd(
            metricas.custo_total_usd
        ),
    )

    coluna_3.metric(
        "Custo médio por chamada calculada",
        formatar_usd(
            metricas.custo_medio_por_chamada,
            casas_decimais=8,
        ),
    )

    if cotacao is not None:

        convertidas = (
            cm.converter_metricas_custos(
                metricas=metricas,
                cotacao=cotacao,
            )
        )

        coluna_1, coluna_2, coluna_3 = (
            st.columns(3)
        )

        coluna_1.metric(
            "Custo conhecido estimado (BRL)",
            formatar_brl(
                convertidas.custo_conhecido_brl
            ),
        )

        coluna_2.metric(
            "Custo total estimado (BRL)",
            formatar_brl(
                convertidas.custo_total_brl
            ),
        )

        coluna_3.metric(
            "Custo médio por chamada calculada",
            formatar_brl(
                convertidas.custo_medio_por_chamada_brl,
                casas_decimais=8,
            ),
        )

    st.caption(
        "Os valores representam estimativas "
        "calculadas com tarifas de referência. "
        "Não representam necessariamente "
        "o faturamento efetivo do provedor."
    )

    if metricas.total_chamadas == 0:

        st.info(
            "Nenhuma chamada registrada "
            "no período selecionado."
        )

    elif metricas.chamadas_custo_determinado == 0:

        st.warning(
            "Nenhuma chamada possui custo "
            "integralmente determinado. "
            "O subtotal conhecido igual a zero "
            "não significa utilização gratuita."
        )

    elif not metricas.custo_completo:

        st.warning(
            "Existem chamadas com custo "
            "indeterminado. O subtotal conhecido "
            "não representa o custo total "
            "de utilização."
        )


def renderizar_cobertura_financeira(
    metricas: mc.MetricasCustosIA,
) -> None:

    st.markdown(
        "### Cobertura financeira"
    )

    coluna_1, coluna_2, coluna_3 = st.columns(3)

    coluna_1.metric(
        "Total de chamadas",
        formatar_inteiro(
            metricas.total_chamadas
        ),
    )

    coluna_2.metric(
        "Chamadas com custo determinado",
        formatar_inteiro(
            metricas.chamadas_custo_determinado
        ),
    )

    coluna_3.metric(
        "Chamadas com custo indeterminado",
        formatar_inteiro(
            metricas.chamadas_custo_indeterminado
        ),
    )

    coluna_1, coluna_2, coluna_3 = st.columns(3)

    coluna_1.metric(
        "Chamadas com tarifa",
        formatar_inteiro(
            metricas.chamadas_com_tarifa
        ),
    )

    coluna_2.metric(
        "Chamadas sem tarifa",
        formatar_inteiro(
            metricas.chamadas_sem_tarifa
        ),
    )

    coluna_3.metric(
        "Registros com dados inválidos",
        formatar_inteiro(
            metricas.chamadas_dados_invalidos
        ),
    )

    if metricas.total_chamadas > 0:

        st.progress(
            metricas.cobertura_financeira / 100,
            text=(
                "Cobertura financeira: "
                + formatar_percentual(
                    metricas.cobertura_financeira
                )
            ),
        )

        st.progress(
            metricas.cobertura_tarifas / 100,
            text=(
                "Cobertura tarifária registrada: "
                + formatar_percentual(
                    metricas.cobertura_tarifas
                )
            ),
        )

    else:

        st.caption(
            "Cobertura indisponível: "
            "não existem chamadas no período."
        )

    if metricas.chamadas_dados_invalidos > 0:

        st.caption(
            "Registros com dados inválidos "
            "podem não estar classificados "
            "quanto à disponibilidade de tarifa."
        )

    st.caption(
        "Situação financeira: "
        + ROTULOS_SITUACAO.get(
            metricas.situacao,
            metricas.situacao,
        )
    )


def gerar_composicao_custos(
    metricas: mc.MetricasCustosIA,
    cotacao: cm.CotacaoCambial | None = None,
) -> list[dict]:

    componentes = (

        ("Entrada", metricas.custo_entrada_usd),

        ("Saída", metricas.custo_saida_usd),

        (
            "Pensamento",
            metricas.custo_pensamento_usd,
        ),

        ("Cache", metricas.custo_cache_usd),
    )

    dados = []

    for categoria, valor in componentes:

        linha = {

            "Categoria": categoria,

            "Custo USD": format(valor, "f"),
        }

        if cotacao is not None:

            valor_brl = (
                cm.converter_usd_para_brl(
                    valor,
                    cotacao,
                )
            )

            linha["Custo BRL"] = format(
                valor_brl,
                "f",
            )

        dados.append(linha)

    return dados


def renderizar_composicao_custos(
    metricas: mc.MetricasCustosIA,
    cotacao: cm.CotacaoCambial | None = None,
) -> None:

    st.markdown(
        "### Composição dos custos conhecidos"
    )

    if metricas.chamadas_custo_determinado == 0:

        st.info(
            "Não existem chamadas com custo "
            "determinado para compor o gráfico."
        )

        return

    dados = gerar_composicao_custos(
        metricas,
        cotacao,
    )

    if metricas.custo_conhecido_usd > 0:

        grafico = [

            {
                "Categoria": item["Categoria"],
                "USD": float(item["Custo USD"]),
            }

            for item in dados
        ]

        st.bar_chart(
            pd.DataFrame(grafico),
            x="Categoria",
            y="USD",
        )

    else:

        st.info(
            "As chamadas determinadas possuem "
            "custo estimado igual a zero."
        )

    st.dataframe(
        dados,
        width="stretch",
        hide_index=True,
    )

    st.caption(
        "A composição considera somente chamadas "
        "integralmente calculadas. Os valores "
        "monetários da tabela preservam a "
        "precisão decimal original."
    )


def gerar_tabela_motivos(
    metricas: mc.MetricasCustosIA,
) -> list[dict]:

    return [

        {
            "Motivo": ROTULOS_MOTIVOS.get(
                motivo,
                motivo,
            ),
            "Ocorrências": quantidade,
        }

        for motivo, quantidade in sorted(
            metricas.motivos_indeterminacao,
            key=lambda item: (
                -item[1],
                item[0],
            ),
        )
    ]


def renderizar_motivos_indeterminacao(
    metricas: mc.MetricasCustosIA,
) -> None:

    st.markdown(
        "### Motivos de indeterminação"
    )

    dados = gerar_tabela_motivos(
        metricas
    )

    if not dados:

        st.info(
            "Nenhum motivo de indeterminação "
            "registrado para os filtros selecionados."
        )

        return

    st.dataframe(
        dados,
        width="stretch",
        hide_index=True,
    )

    st.caption(
        "Uma mesma chamada pode possuir mais "
        "de um motivo de indeterminação. "
        "A soma das ocorrências pode superar "
        "o número de chamadas indeterminadas."
    )


def carregar_custos_por_modelo(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    modelos: list[dict],
    provedor: str | None = None,
    modelo: str | None = None,
    data_referencia_tarifas: date | None = None,
) -> list[mc.MetricasCustosIA]:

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

            metricas = mc.gerar_metricas_custos_ia(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
                provedor=provedor_item,
                modelo=modelo_item,
                modalidade="standard",
                plano="pago",
                data_referencia_tarifas=(
                    data_referencia_tarifas
                ),
            )

            resultado.append(metricas)

    return resultado


def gerar_tabela_custos_modelos(
    metricas_modelos: list[mc.MetricasCustosIA],
    cotacao: cm.CotacaoCambial | None = None,
) -> list[dict]:

    ordenados = sorted(

        metricas_modelos,

        key=lambda item: (

            -item.custo_conhecido_usd,

            item.provedor or "",

            item.modelo or "",
        ),
    )

    dados = []

    for item in ordenados:

        linha = {

            "Provedor": item.provedor,

            "Modelo": item.modelo,

            "Chamadas": item.total_chamadas,

            "Custos determinados": (
                item.chamadas_custo_determinado
            ),

            "Custos indeterminados": (
                item.chamadas_custo_indeterminado
            ),

            "Cobertura financeira (%)": (
                item.cobertura_financeira
            ),

            "Custo conhecido USD": format(
                item.custo_conhecido_usd,
                "f",
            ),

            "Custo total USD": (
                format(item.custo_total_usd, "f")
                if item.custo_total_usd is not None
                else None
            ),

            "Situação": ROTULOS_SITUACAO.get(
                item.situacao,
                item.situacao,
            ),
        }

        if cotacao is not None:

            convertidas = cm.converter_metricas_custos(
                metricas=item,
                cotacao=cotacao,
            )

            linha["Custo conhecido BRL"] = format(
                convertidas.custo_conhecido_brl,
                "f",
            )

            linha["Custo total BRL"] = (

                format(
                    convertidas.custo_total_brl,
                    "f",
                )

                if convertidas.custo_total_brl
                is not None

                else None
            )

        dados.append(linha)

    return dados


def verificar_consistencia_custos_modelos(
    metricas: mc.MetricasCustosIA,
    metricas_modelos: list[mc.MetricasCustosIA],
) -> bool:

    campos = (

        "total_chamadas",

        "chamadas_sucesso",

        "chamadas_erro",

        "chamadas_com_tarifa",

        "chamadas_sem_tarifa",

        "chamadas_custo_determinado",

        "chamadas_custo_indeterminado",

        "chamadas_dados_invalidos",
    )

    for campo in campos:

        total = sum(
            getattr(item, campo)
            for item in metricas_modelos
        )

        if total != getattr(metricas, campo):

            return False

    campos_monetarios = (

        "custo_entrada_usd",

        "custo_saida_usd",

        "custo_pensamento_usd",

        "custo_cache_usd",

        "custo_conhecido_usd",
    )

    for campo in campos_monetarios:

        total = Decimal("0")

        for item in metricas_modelos:

            total = mc.somar_valores_monetarios(
                total,
                getattr(item, campo),
            )

        if total != getattr(metricas, campo):

            return False

    return True


def renderizar_custos_por_modelo(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    modelos: list[dict],
    metricas: mc.MetricasCustosIA,
    cotacao: cm.CotacaoCambial | None,
) -> None:

    st.markdown(
        "### Análise financeira por modelo"
    )

    if metricas.total_chamadas == 0:

        st.info(
            "Nenhum modelo possui chamadas "
            "para os filtros selecionados."
        )

        return

    exibir = st.checkbox(
        "Carregar detalhamento financeiro por modelo",
        value=False,
        key=f"custos_detalhar_modelos_{empresa_id}",
    )

    if not exibir:

        st.caption(
            "O detalhamento é carregado sob demanda "
            "para reduzir consultas ao banco."
        )

        return

    try:

        with st.spinner(
            "Calculando custos por modelo..."
        ):

            resultados = carregar_custos_por_modelo(
                fabrica,
                empresa_id=empresa_id,
                periodo=periodo,
                modelos=modelos,
                provedor=metricas.provedor,
                modelo=metricas.modelo,
                data_referencia_tarifas=(
                    metricas.data_referencia_tarifas
                ),
            )

    except Exception as erro:

        LOGGER.warning(
            "Falha nos custos por modelo: %s.",
            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "os custos por modelo."
        )

        return

    if not verificar_consistencia_custos_modelos(
        metricas,
        resultados,
    ):

        st.warning(
            "Os indicadores apresentam divergências. "
            "Os registros podem ter sido atualizados "
            "durante o carregamento. "
            "Atualize o painel."
        )

        return

    dados = gerar_tabela_custos_modelos(
        resultados,
        cotacao,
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
            "USD": float(
                item.custo_conhecido_usd
            ),
        }

        for item in resultados

        if item.custo_conhecido_usd > 0
    ]

    if grafico:

        st.bar_chart(
            pd.DataFrame(grafico),
            x="Modelo",
            y="USD",
            horizontal=True,
        )

    st.caption(
        "A ordenação utiliza o custo conhecido "
        "de cada modelo, não necessariamente "
        "seu custo total efetivo."
    )


def renderizar_catalogo_tarifas() -> None:

    st.markdown(
        "### Catálogo de tarifas cadastradas"
    )

    with st.expander(
        "Consultar tarifas de referência"
    ):

        tarifas = ti.listar_tarifas()

        if not tarifas:

            st.info(
                "Nenhuma tarifa cadastrada."
            )

            return

        dados = []

        for tarifa in tarifas:

            dados.append({

                "Provedor": tarifa.provedor,

                "Modelo": tarifa.modelo,

                "Moeda": tarifa.moeda,

                "Modalidade": tarifa.modalidade,

                "Plano": tarifa.plano,

                "Entrada / 1M": format(
                    tarifa.preco_entrada,
                    "f",
                ),

                "Saída / 1M": format(
                    tarifa.preco_saida,
                    "f",
                ),

                "Pensamento / 1M": format(
                    tarifa.preco_pensamento,
                    "f",
                ),

                "Cache / 1M": (
                    format(tarifa.preco_cache, "f")
                    if tarifa.preco_cache is not None
                    else None
                ),

                "Início da vigência": (
                    tarifa.vigencia_inicio.isoformat()
                ),

                "Fim da vigência (exclusivo)": (
                    tarifa.vigencia_fim.isoformat()
                    if tarifa.vigencia_fim is not None
                    else None
                ),

                "Data de verificação": (
                    tarifa.data_verificacao.isoformat()
                ),

                "Fonte": tarifa.fonte,
            })

        st.dataframe(
            dados,
            width="stretch",
            hide_index=True,
        )

        st.caption(
            "Os preços são expressos por um milhão "
            "de tokens. A data de verificação "
            "corresponde ao catálogo cadastrado "
            "no projeto. Não existe atualização "
            "automática de tarifas nesta etapa."
        )


def renderizar_metricas_custos(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> None:
    """
    Renderiza os indicadores financeiros.

    A autorização administrativa deve ser
    validada antes da utilização.

    Uso restrito ao ambiente local enquanto
    os controles de acesso administrativos
    não forem implementados.
    """

    st.subheader(
        "Indicadores financeiros da IA"
    )

    st.caption(
        "Estimativas de custos com tarifas "
        "de referência do plano pago, "
        "modalidade standard."
    )

    try:

        modelos = carregar_modelos_financeiros(
            fabrica,
            empresa_id=empresa_id,
            periodo=periodo,
        )

    except Exception as erro:

        LOGGER.warning(
            "Falha nos modelos financeiros: %s.",
            type(erro).__name__,
        )

        st.error(
            "Não foi possível carregar "
            "os modelos disponíveis."
        )

        return

    provedor, modelo = selecionar_filtros_financeiros(
        modelos,
        empresa_id=empresa_id,
    )

    data_referencia = selecionar_referencia_tarifaria(
        empresa_id
    )

    cotacao = selecionar_cotacao(
        empresa_id
    )

    st.divider()

    try:

        with st.spinner(
            "Calculando indicadores financeiros..."
        ):

            metricas = carregar_metricas_financeiras(
                fabrica,
                empresa_id=empresa_id,
                periodo=periodo,
                provedor=provedor,
                modelo=modelo,
                data_referencia_tarifas=data_referencia,
            )

    except Exception as erro:

        LOGGER.warning(
            "Falha nos indicadores financeiros: %s.",
            type(erro).__name__,
        )

        st.error(
            "Não foi possível calcular "
            "os indicadores financeiros."
        )

        return

    renderizar_resumo_financeiro(
        metricas,
        cotacao,
    )

    st.divider()

    renderizar_cobertura_financeira(
        metricas
    )

    st.divider()

    renderizar_composicao_custos(
        metricas,
        cotacao,
    )

    st.divider()

    renderizar_motivos_indeterminacao(
        metricas
    )

    st.divider()

    renderizar_custos_por_modelo(
        fabrica,
        empresa_id=empresa_id,
        periodo=periodo,
        modelos=modelos,
        metricas=metricas,
        cotacao=cotacao,
    )

    st.divider()

    renderizar_catalogo_tarifas()

    st.caption(
        "As estimativas não incluem impostos, "
        "IOF, spread cambial, infraestrutura, "
        "armazenamento ou outras despesas "
        "operacionais da aplicação."
    )