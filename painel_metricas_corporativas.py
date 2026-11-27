import logging
from datetime import date, timedelta
import streamlit as st
import banco
import periodos_metricas as pm
import metricas_corporativas as mc
import metricas_utilizacao_ia as mu
import painel_metricas_usuarios as pmu
import painel_metricas_tokens as pmt
import painel_metricas_custos as pmcusto
import painel_metricas_desempenho as pmd
import painel_exportacao_metricas as pem
LOGGER = logging.getLogger(__name__)
SECOES_METRICAS = (
    "Visão geral",
    "Usuários",
    "Tokens e modelos",
    "Custos financeiros",
    "Desempenho",
    "Exportação",
)
PERIODO_PADRAO = "ultimos_30_dias"


def formatar_inteiro(valor: int) -> str:
    """Formata números inteiros no padrão brasileiro."""
    return f"{valor:,}".replace(",", ".")


def formatar_percentual(valor: float) -> str:
    """Formata indicadores percentuais."""
    return (
        f"{valor:.2f}"
        .replace(".", ",")
        + "%"
    )


def selecionar_periodo_metricas(
    empresa_id: str,
) -> pm.PeriodoMetricas | None:
    """
    Apresenta os filtros de período.
    As chaves dos componentes incluem a empresa
    para evitar reaproveitamento indevido dos
    filtros ao trocar o contexto empresarial.
    """
    opcoes = list(
        pm.PERIODOS_VALIDOS
    )
    identificador = st.selectbox(
        "Período de análise",
        options=opcoes,
        index=opcoes.index(
            PERIODO_PADRAO
        ),
        format_func=lambda item: (
            pm.ROTULOS_PERIODOS[item]
        ),
        key=f"metricas_periodo_{empresa_id}",
    )
    try:
        if identificador == "personalizado":
            hoje = pm.obter_data_atual()
            coluna_inicio, coluna_fim = st.columns(2)
            with coluna_inicio:
                data_inicio = st.date_input(
                    "Data inicial",
                    value=hoje - timedelta(days=29),
                    key=f"metricas_inicio_{empresa_id}",
                )
            with coluna_fim:
                data_fim = st.date_input(
                    "Data final",
                    value=hoje,
                    key=f"metricas_fim_{empresa_id}",
                )
            return pm.resolver_periodo(
                identificador,
                data_inicio=data_inicio,
                data_fim=data_fim,
            )
        return pm.resolver_periodo(
            identificador
        )
    except pm.ErroPeriodoMetricas as erro:
        st.error(str(erro))
        return None


def descrever_periodo(
    periodo: pm.PeriodoMetricas,
) -> str:
    """Retorna a descrição do intervalo selecionado."""
    if (
        periodo.data_inicio is None
        or periodo.data_fim is None
    ):
        return "Todo o histórico disponível"
    inicio = periodo.data_inicio.strftime(
        "%d/%m/%Y"
    )
    fim = periodo.data_fim.strftime(
        "%d/%m/%Y"
    )
    return (
        f"{inicio} até {fim}"
        f" — {periodo.quantidade_dias} dia(s)"
    )


def carregar_visao_geral(
    fabrica,
    *,
    empresa_id: str,
    periodo: pm.PeriodoMetricas,
) -> dict:
    """
    Carrega os indicadores gerais.
    Os dados são transformados em estruturas
    independentes da sessão do banco.
    Nenhuma chamada à inteligência artificial
    é realizada por esta função.
    """
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        empresa = mc.gerar_metricas_empresa(
            sessao,
            empresa_id=empresa_id,
            periodo=periodo,
        )
        utilizacao = mu.gerar_metricas_utilizacao_ia(
            sessao,
            empresa_id=empresa_id,
            periodo=periodo,
        )
        return {
            "empresa": (
                mc.metricas_para_dicionario(
                    empresa
                )
            ),
            "utilizacao": (
                mu.metricas_utilizacao_para_dicionario(
                    utilizacao
                )
            ),
        }


def renderizar_visao_geral(
    fabrica,
    *,
    empresa_id: str,
    periodo: pm.PeriodoMetricas,
) -> None:
    """Apresenta os principais indicadores corporativos."""
    st.subheader(
        "Visão geral da empresa"
    )
    try:
        with st.spinner(
            "Carregando indicadores..."
        ):
            dados = carregar_visao_geral(
                fabrica,
                empresa_id=empresa_id,
                periodo=periodo,
            )
    except Exception as erro:
        LOGGER.warning(
            "Falha ao carregar métricas gerais: %s.",
            type(erro).__name__,
        )
        st.error(
            "Não foi possível carregar os "
            "indicadores da empresa."
        )
        return
    empresa = dados["empresa"]
    utilizacao = dados["utilizacao"]
    coluna_1, coluna_2, coluna_3, coluna_4 = (
        st.columns(4)
    )
    coluna_1.metric(
        "Total de consultas",
        formatar_inteiro(
            empresa["total_consultas"]
        ),
    )
    coluna_2.metric(
        "Usuários com consultas",
        formatar_inteiro(
            empresa["usuarios_ativos"]
        ),
    )
    coluna_3.metric(
        "Taxa de respostas completas",
        (
            formatar_percentual(
                empresa["taxa_sucesso"]
            )
            if empresa["total_consultas"] > 0
            else "—"
        ),
    )
    coluna_4.metric(
        "Chamadas à IA registradas",
        formatar_inteiro(
            utilizacao["total_chamadas"]
        ),
    )
    st.divider()
    st.markdown(
        "### Distribuição das consultas"
    )
    coluna_1, coluna_2, coluna_3 = st.columns(3)
    coluna_1.metric(
        "Respondidas",
        formatar_inteiro(
            empresa["consultas_respondidas"]
        ),
    )
    coluna_2.metric(
        "Sem evidência",
        formatar_inteiro(
            empresa["consultas_sem_evidencia"]
        ),
    )
    coluna_3.metric(
        "Erros de consulta",
        formatar_inteiro(
            empresa["erros_consulta"]
        ),
    )
    outras_consultas = max(
        0,
        empresa["total_consultas"]
        - empresa["consultas_respondidas"]
        - empresa["consultas_sem_evidencia"]
        - empresa["erros_consulta"],
    )
    distribuicao = [
        {
            "Resultado": "Respondidas",
            "Quantidade": (
                empresa["consultas_respondidas"]
            ),
        },
        {
            "Resultado": "Sem evidência",
            "Quantidade": (
                empresa["consultas_sem_evidencia"]
            ),
        },
        {
            "Resultado": "Erros",
            "Quantidade": (
                empresa["erros_consulta"]
            ),
        },
        {
            "Resultado": "Outros resultados",
            "Quantidade": outras_consultas,
        },
    ]
    if empresa["total_consultas"] > 0:
        st.bar_chart(
            distribuicao,
            x="Resultado",
            y="Quantidade",
        )
    else:
        st.info(
            "Nenhuma consulta registrada "
            "no período selecionado."
        )
    st.caption(
        "A categoria Outros resultados inclui "
        "respostas parciais ou outros estados "
        "não classificados nos indicadores anteriores."
    )
    st.divider()
    st.markdown(
        "### Utilização da inteligência artificial"
    )
    coluna_1, coluna_2, coluna_3 = st.columns(3)
    coluna_1.metric(
        "Chamadas bem-sucedidas",
        formatar_inteiro(
            utilizacao["chamadas_sucesso"]
        ),
    )
    coluna_2.metric(
        "Chamadas com erro",
        formatar_inteiro(
            utilizacao["chamadas_erro"]
        ),
    )
    coluna_3.metric(
        "Taxa de sucesso da API",
        (
            formatar_percentual(
                utilizacao["taxa_sucesso"]
            )
            if utilizacao["total_chamadas"] > 0
            else "—"
        ),
    )
    st.caption(
        "O sucesso da chamada à API não significa "
        "necessariamente que a resposta foi aprovada "
        "pela validação documental."
    )
    st.divider()
    st.markdown(
        "### Atividade e auditoria"
    )
    coluna_1, coluna_2, coluna_3 = st.columns(3)
    coluna_1.metric(
        "Eventos registrados",
        formatar_inteiro(
            empresa["total_eventos"]
        ),
    )
    coluna_2.metric(
        "Logins",
        formatar_inteiro(
            empresa["total_logins"]
        ),
    )
    coluna_3.metric(
        "Logouts",
        formatar_inteiro(
            empresa["total_logouts"]
        ),
    )
    st.caption(
        "Os indicadores de consultas são derivados "
        "da auditoria. As chamadas à IA são obtidas "
        "dos registros de monitoramento."
    )


def renderizar_painel_metricas(
    fabrica,
    empresa,
) -> None:
    """
    Renderiza o painel de métricas corporativas.
    Recebe a fábrica de sessões e a empresa
    selecionada pelo painel administrativo.
    Este componente não autentica usuários.
    A autorização administrativa é responsabilidade
    do painel principal.
    Uso restrito ao ambiente local até a
    implementação do controle administrativo.
    """
    st.subheader(
        "Métricas e Indicadores"
    )
    if empresa is None:
        st.info(
            "Selecione uma empresa para "
            "visualizar os indicadores."
        )
        return
    empresa_id = empresa.id
    st.caption(
        f"Empresa: {empresa.nome}"
    )
    periodo = selecionar_periodo_metricas(
        empresa_id
    )
    if periodo is None:
        return
    st.caption(
        descrever_periodo(periodo)
    )
    secao = st.radio(
        "Seção de indicadores",
        options=SECOES_METRICAS,
        horizontal=True,
        key=f"metricas_secao_{empresa_id}",
        label_visibility="collapsed",
    )
    st.divider()
    renderizadores = {
        "Visão geral": renderizar_visao_geral,
        "Usuários": pmu.renderizar_metricas_usuarios,
        "Tokens e modelos": pmt.renderizar_metricas_tokens,
        "Custos financeiros": pmcusto.renderizar_metricas_custos,
        "Desempenho": pmd.renderizar_metricas_desempenho,
        "Exportação": pem.renderizar_exportacao_metricas,
    }
    renderizar = renderizadores.get(secao)
    if renderizar is None:
        st.error("Seção de indicadores inválida.")
        return
    renderizar(
        fabrica,
        empresa_id=empresa_id,
        periodo=periodo,
    )
