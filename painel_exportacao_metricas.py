import logging

from datetime import date, datetime, timezone
from decimal import Decimal

import streamlit as st

from sqlalchemy import text

import banco
import metricas_corporativas as mc
import metricas_usuarios as muser
import metricas_utilizacao_ia as mu
import metricas_modelos_ia as mm
import cobertura_tokens_ia as ct
import metricas_custos_ia as mci
import metricas_desempenho_ia as md
import conversao_monetaria_ia as cm
import exportacao_metricas_ia as ex

from periodos_metricas import PeriodoMetricas
from persistencia_utilizacao_ia import validar_empresa


LOGGER = logging.getLogger(__name__)


TIPOS_RELATORIOS = {
    "geral": "Relatório geral da empresa",
    "usuarios": "Indicadores por usuário",
    "tokens": "Consumo de tokens e modelos",
    "financeiro": "Relatório financeiro",
    "desempenho": "Relatório de desempenho",
}


COLUNAS_CONTEXTO = (
    "Empresa",
    "Identificador da empresa",
    "Período",
    "Data inicial",
    "Data final",
    "Gerado em UTC",
)


COLUNAS_GERAL = (
    "Total de consultas",
    "Consultas respondidas",
    "Consultas sem evidência",
    "Erros de consulta",
    "Taxa de respostas completas (%)",
    "Usuários ativos",
    "Eventos de auditoria",
    "Logins",
    "Logouts",
    "Chamadas à IA",
    "Chamadas bem-sucedidas",
    "Chamadas com erro",
    "Taxa de sucesso da API (%)",
    "Total de tokens conhecidos",
    "Cobertura do total de tokens (%)",
)


COLUNAS_USUARIOS = (
    "Nome",
    "E-mail",
    "Perfil",
    "Cadastro ativo",
    "Consultas",
    "Respondidas",
    "Sem evidência",
    "Erros",
    "Consultas com IA",
    "Consultas sem IA",
    "Uso de IA desconhecido",
    "Taxa de respostas completas (%)",
    "Logins",
    "Logouts",
    "Última atividade UTC",
)


COLUNAS_TOKENS = (
    "Escopo",
    "Provedor",
    "Modelo",
    "Chamadas",
    "Chamadas bem-sucedidas",
    "Chamadas com erro",
    "Taxa de sucesso (%)",
    "Tokens de entrada conhecidos",
    "Tokens de saída conhecidos",
    "Total de tokens conhecidos",
    "Tokens de pensamento conhecidos",
    "Tokens de cache conhecidos",
    "Média de tokens por chamada",
    "Cobertura de algum metadado (%)",
    "Cobertura de entrada (%)",
    "Cobertura de saída (%)",
    "Cobertura do total de tokens (%)",
    "Cobertura de pensamento (%)",
    "Cobertura de cache (%)",
    "Cobertura integral (%)",
    "Participação nas chamadas (%)",
    "Participação nos tokens conhecidos (%)",
)


COLUNAS_FINANCEIRO = (
    "Escopo",
    "Provedor",
    "Modelo",
    "Modalidade",
    "Plano de referência",
    "Chamadas",
    "Chamadas com tarifa",
    "Chamadas sem tarifa",
    "Chamadas com dados inválidos",
    "Custos determinados",
    "Custos indeterminados",
    "Cobertura financeira (%)",
    "Cobertura tarifária (%)",
    "Custo de entrada USD",
    "Custo de saída USD",
    "Custo de pensamento USD",
    "Custo de cache USD",
    "Custo conhecido USD",
    "Custo total USD",
    "Custo médio USD",
    "Custo conhecido BRL",
    "Custo total BRL",
    "Custo médio BRL",
    "Cotação USD BRL",
    "Data da cotação",
    "Fonte da cotação",
    "Simulação tarifária",
    "Data de referência tarifária",
    "Situação",
    "Motivos de indeterminação",
    "Natureza dos valores",
)


COLUNAS_DESEMPENHO = (
    "Escopo",
    "Provedor",
    "Modelo",
    "Chamadas",
    "Sucessos",
    "Erros",
    "Taxa de sucesso (%)",
    "Durações válidas",
    "Durações inválidas",
    "Cobertura de duração (%)",
    "Tempo médio (s)",
    "Menor duração (s)",
    "Maior duração (s)",
    "P50 (s)",
    "P90 (s)",
    "P95 (s)",
    "P99 (s)",
    "Tempo médio de sucesso (s)",
    "Tempo médio de erro (s)",
    "Meta (s)",
    "Chamadas dentro da meta",
    "Chamadas acima da meta",
    "Dentro da meta (%)",
    "Acima da meta (%)",
    "Situação",
)


COLUNAS_RELATORIOS = {
    "geral": COLUNAS_GERAL,
    "usuarios": COLUNAS_USUARIOS,
    "tokens": COLUNAS_TOKENS,
    "financeiro": COLUNAS_FINANCEIRO,
    "desempenho": COLUNAS_DESEMPENHO,
}


class ErroPainelExportacaoMetricas(ValueError):
    """Erro controlado da central de exportação."""


def validar_tipo_relatorio(tipo: str) -> str:

    if (
        not isinstance(tipo, str)
        or tipo not in TIPOS_RELATORIOS
    ):

        raise ErroPainelExportacaoMetricas(
            "Tipo de relatório inválido."
        )

    return tipo


def obter_colunas_relatorio(
    tipo: str,
) -> tuple[str, ...]:

    tipo = validar_tipo_relatorio(tipo)

    return (
        COLUNAS_CONTEXTO
        + COLUNAS_RELATORIOS[tipo]
    )


def obter_identificador_periodo(
    periodo: PeriodoMetricas,
) -> str:

    if (
        periodo.data_inicio is None
        or periodo.data_fim is None
    ):

        return periodo.identificador

    return (
        f"{periodo.identificador}_"
        f"{periodo.data_inicio.isoformat()}_"
        f"{periodo.data_fim.isoformat()}"
    )


def percentual_disponivel(
    valor: float,
    denominador: int,
) -> float | None:

    if denominador <= 0:

        return None

    return valor


def obter_contexto_relatorio(
    *,
    empresa,
    periodo: PeriodoMetricas,
    gerado_em: datetime,
) -> dict:

    return {
        "Empresa": empresa.nome,

        "Identificador da empresa": empresa.slug,

        "Período": periodo.identificador,

        "Data inicial": periodo.data_inicio,

        "Data final": periodo.data_fim,

        "Gerado em UTC": gerado_em,
    }


def adicionar_contexto_registros(
    registros: list[dict],
    contexto: dict,
) -> list[dict]:

    resultado = []

    for registro in registros:

        if set(registro) & set(contexto):

            raise ErroPainelExportacaoMetricas(
                "O registro possui campos "
                "reservados ao contexto."
            )

        resultado.append({
            **contexto,
            **registro,
        })

    return resultado


def preparar_transacao_leitura(sessao) -> None:
    """
    No PostgreSQL, utiliza uma fotografia
    transacional consistente dos registros.

    A configuração é aplicada antes das
    consultas de métricas.
    """

    if sessao.get_bind().dialect.name == "postgresql":

        sessao.execute(
            text(
                "SET TRANSACTION ISOLATION LEVEL "
                "REPEATABLE READ, READ ONLY"
            )
        )


def gerar_registros_gerais(
    sessao,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> list[dict]:

    empresa = mc.metricas_para_dicionario(
        mc.gerar_metricas_empresa(
            sessao,
            empresa_id=empresa_id,
            periodo=periodo,
        )
    )

    utilizacao = mu.gerar_metricas_utilizacao_ia(
        sessao,
        empresa_id=empresa_id,
        periodo=periodo,
    )

    return [{
        "Total de consultas": (
            empresa["total_consultas"]
        ),

        "Consultas respondidas": (
            empresa["consultas_respondidas"]
        ),

        "Consultas sem evidência": (
            empresa["consultas_sem_evidencia"]
        ),

        "Erros de consulta": (
            empresa["erros_consulta"]
        ),

        "Taxa de respostas completas (%)": (
            percentual_disponivel(
                empresa["taxa_sucesso"],
                empresa["total_consultas"],
            )
        ),

        "Usuários ativos": (
            empresa["usuarios_ativos"]
        ),

        "Eventos de auditoria": (
            empresa["total_eventos"]
        ),

        "Logins": empresa["total_logins"],

        "Logouts": empresa["total_logouts"],

        "Chamadas à IA": (
            utilizacao.total_chamadas
        ),

        "Chamadas bem-sucedidas": (
            utilizacao.chamadas_sucesso
        ),

        "Chamadas com erro": (
            utilizacao.chamadas_erro
        ),

        "Taxa de sucesso da API (%)": (
            percentual_disponivel(
                utilizacao.taxa_sucesso,
                utilizacao.total_chamadas,
            )
        ),

        "Total de tokens conhecidos": (
            utilizacao.tokens_total
            if utilizacao.chamadas_com_total_tokens > 0
            else None
        ),

        "Cobertura do total de tokens (%)": (
            percentual_disponivel(
                utilizacao.cobertura_total_tokens,
                utilizacao.total_chamadas,
            )
        ),
    }]


def gerar_registros_usuarios(
    sessao,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> list[dict]:

    usuarios = muser.gerar_metricas_usuarios(
        sessao,
        empresa_id=empresa_id,
        somente_ativos=False,
        periodo=periodo,
    )

    return [
        {
            "Nome": item.nome,

            "E-mail": item.email,

            "Perfil": item.perfil,

            "Cadastro ativo": item.ativo,

            "Consultas": item.total_consultas,

            "Respondidas": item.consultas_respondidas,

            "Sem evidência": (
                item.consultas_sem_evidencia
            ),

            "Erros": item.erros_consulta,

            "Consultas com IA": (
                item.consultas_com_ia
            ),

            "Consultas sem IA": (
                item.consultas_sem_ia
            ),

            "Uso de IA desconhecido": (
                item.consultas_uso_ia_desconhecido
            ),

            "Taxa de respostas completas (%)": (
                percentual_disponivel(
                    item.taxa_sucesso,
                    item.total_consultas,
                )
            ),

            "Logins": item.total_logins,

            "Logouts": item.total_logouts,

            "Última atividade UTC": (
                item.ultima_atividade
            ),
        }

        for item in usuarios
    ]


def obter_tokens_conhecidos(
    cobertura: ct.CoberturaTokensIA,
    categoria: str,
) -> int | None:

    item = cobertura.obter_categoria(
        categoria
    )

    if not item.possui_dados:

        return None

    return item.tokens_conhecidos


def obter_percentual_categoria(
    cobertura: ct.CoberturaTokensIA,
    categoria: str,
) -> float | None:

    item = cobertura.obter_categoria(
        categoria
    )

    return percentual_disponivel(
        item.cobertura_percentual,
        item.total_chamadas,
    )


def gerar_linha_tokens(
    *,
    metricas,
    cobertura: ct.CoberturaTokensIA,
    escopo: str,
    provedor: str | None = None,
    modelo: str | None = None,
    participacao_chamadas: float | None = None,
    participacao_tokens: float | None = None,
) -> dict:

    total = metricas.total_chamadas

    if total != cobertura.total_chamadas:

        raise ErroPainelExportacaoMetricas(
            "Divergência nos indicadores de tokens."
        )

    for categoria in ct.CATEGORIAS_TOKENS:

        if (
            cobertura.obter_categoria(
                categoria
            ).tokens_conhecidos
            != getattr(metricas, categoria)
        ):

            raise ErroPainelExportacaoMetricas(
                "Divergência no consumo de tokens."
            )

    if (
        cobertura.obter_categoria(
            "tokens_total"
        ).chamadas_com_dados
        != metricas.chamadas_com_total_tokens
    ):

        raise ErroPainelExportacaoMetricas(
            "Divergência na cobertura de tokens."
        )

    return {
        "Escopo": escopo,

        "Provedor": provedor,

        "Modelo": modelo,

        "Chamadas": total,

        "Chamadas bem-sucedidas": (
            metricas.chamadas_sucesso
        ),

        "Chamadas com erro": (
            metricas.chamadas_erro
        ),

        "Taxa de sucesso (%)": (
            percentual_disponivel(
                metricas.taxa_sucesso,
                total,
            )
        ),

        "Tokens de entrada conhecidos": (
            obter_tokens_conhecidos(
                cobertura,
                "tokens_entrada",
            )
        ),

        "Tokens de saída conhecidos": (
            obter_tokens_conhecidos(
                cobertura,
                "tokens_saida",
            )
        ),

        "Total de tokens conhecidos": (
            obter_tokens_conhecidos(
                cobertura,
                "tokens_total",
            )
        ),

        "Tokens de pensamento conhecidos": (
            obter_tokens_conhecidos(
                cobertura,
                "tokens_pensamento",
            )
        ),

        "Tokens de cache conhecidos": (
            obter_tokens_conhecidos(
                cobertura,
                "tokens_cache",
            )
        ),

        "Média de tokens por chamada": (
            metricas.media_tokens_por_chamada
        ),

        "Cobertura de algum metadado (%)": (
            percentual_disponivel(
                metricas.cobertura_metadados,
                total,
            )
        ),

        "Cobertura de entrada (%)": (
            obter_percentual_categoria(
                cobertura,
                "tokens_entrada",
            )
        ),

        "Cobertura de saída (%)": (
            obter_percentual_categoria(
                cobertura,
                "tokens_saida",
            )
        ),

        "Cobertura do total de tokens (%)": (
            obter_percentual_categoria(
                cobertura,
                "tokens_total",
            )
        ),

        "Cobertura de pensamento (%)": (
            obter_percentual_categoria(
                cobertura,
                "tokens_pensamento",
            )
        ),

        "Cobertura de cache (%)": (
            obter_percentual_categoria(
                cobertura,
                "tokens_cache",
            )
        ),

        "Cobertura integral (%)": (
            percentual_disponivel(
                cobertura.cobertura_integral,
                total,
            )
        ),

        "Participação nas chamadas (%)": (
            participacao_chamadas
        ),

        "Participação nos tokens conhecidos (%)": (
            participacao_tokens
        ),
    }


def gerar_registros_tokens(
    sessao,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    incluir_modelos: bool = True,
) -> list[dict]:

    utilizacao = mu.gerar_metricas_utilizacao_ia(
        sessao,
        empresa_id=empresa_id,
        periodo=periodo,
    )

    cobertura = ct.gerar_cobertura_tokens_ia(
        sessao,
        empresa_id=empresa_id,
        periodo=periodo,
    )

    registros = [
        gerar_linha_tokens(
            metricas=utilizacao,
            cobertura=cobertura,
            escopo="Consolidado",
        )
    ]

    if not incluir_modelos:

        return registros

    modelos = mm.gerar_metricas_modelos_ia(
        sessao,
        empresa_id=empresa_id,
        periodo=periodo,
    )

    for modelo in modelos:

        cobertura_modelo = (
            ct.gerar_cobertura_tokens_ia(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
                provedor=modelo.provedor,
                modelo=modelo.modelo,
            )
        )

        registros.append(
            gerar_linha_tokens(
                metricas=modelo,
                cobertura=cobertura_modelo,
                escopo="Modelo",
                provedor=modelo.provedor,
                modelo=modelo.modelo,
                participacao_chamadas=(
                    modelo.participacao_chamadas
                ),
                participacao_tokens=(
                    modelo.participacao_tokens
                    if (
                        utilizacao.tokens_total > 0
                        and modelo.chamadas_com_total_tokens > 0
                    )
                    else None
                ),
            )
        )

    return registros


def gerar_linha_financeira(
    metricas: mci.MetricasCustosIA,
    *,
    escopo: str,
    cotacao: cm.CotacaoCambial | None = None,
) -> dict:

    convertidas = (
        cm.converter_metricas_custos(
            metricas=metricas,
            cotacao=cotacao,
        )
        if cotacao is not None
        else None
    )

    motivos = "; ".join(
        f"{motivo}: {quantidade}"

        for motivo, quantidade
        in metricas.motivos_indeterminacao
    )

    return {
        "Escopo": escopo,

        "Provedor": metricas.provedor,

        "Modelo": metricas.modelo,

        "Modalidade": metricas.modalidade,

        "Plano de referência": metricas.plano,

        "Chamadas": metricas.total_chamadas,

        "Chamadas com tarifa": (
            metricas.chamadas_com_tarifa
        ),

        "Chamadas sem tarifa": (
            metricas.chamadas_sem_tarifa
        ),

        "Chamadas com dados inválidos": (
            metricas.chamadas_dados_invalidos
        ),

        "Custos determinados": (
            metricas.chamadas_custo_determinado
        ),

        "Custos indeterminados": (
            metricas.chamadas_custo_indeterminado
        ),

        "Cobertura financeira (%)": (
            percentual_disponivel(
                metricas.cobertura_financeira,
                metricas.total_chamadas,
            )
        ),

        "Cobertura tarifária (%)": (
            percentual_disponivel(
                metricas.cobertura_tarifas,
                metricas.total_chamadas,
            )
        ),

        "Custo de entrada USD": (
            metricas.custo_entrada_usd
        ),

        "Custo de saída USD": (
            metricas.custo_saida_usd
        ),

        "Custo de pensamento USD": (
            metricas.custo_pensamento_usd
        ),

        "Custo de cache USD": (
            metricas.custo_cache_usd
        ),

        "Custo conhecido USD": (
            metricas.custo_conhecido_usd
        ),

        "Custo total USD": (
            metricas.custo_total_usd
        ),

        "Custo médio USD": (
            metricas.custo_medio_por_chamada
        ),

        "Custo conhecido BRL": (
            convertidas.custo_conhecido_brl
            if convertidas is not None
            else None
        ),

        "Custo total BRL": (
            convertidas.custo_total_brl
            if convertidas is not None
            else None
        ),

        "Custo médio BRL": (
            convertidas.custo_medio_por_chamada_brl
            if convertidas is not None
            else None
        ),

        "Cotação USD BRL": (
            cotacao.valor
            if cotacao is not None
            else None
        ),

        "Data da cotação": (
            cotacao.data_referencia
            if cotacao is not None
            else None
        ),

        "Fonte da cotação": (
            cotacao.fonte
            if cotacao is not None
            else None
        ),

        "Simulação tarifária": (
            metricas.data_referencia_tarifas
            is not None
        ),

        "Data de referência tarifária": (
            metricas.data_referencia_tarifas
        ),

        "Situação": metricas.situacao,

        "Motivos de indeterminação": motivos,

        "Natureza dos valores": (
            "Estimativa de referência. "
            "Não representa faturamento efetivo. "
            "O custo conhecido exclui chamadas "
            "com custo indeterminado."
        ),
    }


def gerar_registros_financeiros(
    sessao,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    incluir_modelos: bool = True,
    cotacao: cm.CotacaoCambial | None = None,
    data_referencia_tarifas: date | None = None,
) -> list[dict]:

    argumentos = {
        "empresa_id": empresa_id,
        "periodo": periodo,
        "modalidade": "standard",
        "plano": "pago",
        "data_referencia_tarifas": (
            data_referencia_tarifas
        ),
    }

    metricas = mci.gerar_metricas_custos_ia(
        sessao,
        **argumentos,
    )

    registros = [
        gerar_linha_financeira(
            metricas,
            escopo="Consolidado",
            cotacao=cotacao,
        )
    ]

    if not incluir_modelos:

        return registros

    modelos = mm.gerar_metricas_modelos_ia(
        sessao,
        empresa_id=empresa_id,
        periodo=periodo,
    )

    for modelo in modelos:

        custos = mci.gerar_metricas_custos_ia(
            sessao,
            provedor=modelo.provedor,
            modelo=modelo.modelo,
            **argumentos,
        )

        registros.append(
            gerar_linha_financeira(
                custos,
                escopo="Modelo",
                cotacao=cotacao,
            )
        )

    return registros


def gerar_linha_desempenho(
    metricas: md.MetricasDesempenhoIA,
    *,
    escopo: str,
) -> dict:

    segundos = md.milissegundos_para_segundos

    return {
        "Escopo": escopo,

        "Provedor": metricas.provedor,

        "Modelo": metricas.modelo,

        "Chamadas": metricas.total_chamadas,

        "Sucessos": metricas.chamadas_sucesso,

        "Erros": metricas.chamadas_erro,

        "Taxa de sucesso (%)": (
            percentual_disponivel(
                metricas.taxa_sucesso,
                metricas.total_chamadas,
            )
        ),

        "Durações válidas": (
            metricas.chamadas_duracao_valida
        ),

        "Durações inválidas": (
            metricas.chamadas_duracao_invalida
        ),

        "Cobertura de duração (%)": (
            percentual_disponivel(
                metricas.cobertura_duracao,
                metricas.total_chamadas,
            )
        ),

        "Tempo médio (s)": (
            segundos(metricas.duracao_media_ms)
        ),

        "Menor duração (s)": (
            segundos(metricas.duracao_minima_ms)
        ),

        "Maior duração (s)": (
            segundos(metricas.duracao_maxima_ms)
        ),

        "P50 (s)": segundos(metricas.p50_ms),

        "P90 (s)": segundos(metricas.p90_ms),

        "P95 (s)": segundos(metricas.p95_ms),

        "P99 (s)": segundos(metricas.p99_ms),

        "Tempo médio de sucesso (s)": (
            segundos(metricas.duracao_media_sucesso_ms)
        ),

        "Tempo médio de erro (s)": (
            segundos(metricas.duracao_media_erro_ms)
        ),

        "Meta (s)": segundos(metricas.meta_ms),

        "Chamadas dentro da meta": (
            metricas.chamadas_dentro_meta
        ),

        "Chamadas acima da meta": (
            metricas.chamadas_acima_meta
        ),

        "Dentro da meta (%)": (
            percentual_disponivel(
                metricas.percentual_dentro_meta,
                metricas.chamadas_duracao_valida,
            )
        ),

        "Acima da meta (%)": (
            percentual_disponivel(
                metricas.percentual_acima_meta,
                metricas.chamadas_duracao_valida,
            )
        ),

        "Situação": metricas.situacao,
    }


def gerar_registros_desempenho(
    sessao,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
    incluir_modelos: bool = True,
    meta_ms: float = md.META_PADRAO_MS,
) -> list[dict]:

    argumentos = {
        "empresa_id": empresa_id,
        "periodo": periodo,
        "meta_ms": meta_ms,
    }

    metricas = md.gerar_metricas_desempenho_ia(
        sessao,
        **argumentos,
    )

    registros = [
        gerar_linha_desempenho(
            metricas,
            escopo="Consolidado",
        )
    ]

    if not incluir_modelos:

        return registros

    modelos = mm.gerar_metricas_modelos_ia(
        sessao,
        empresa_id=empresa_id,
        periodo=periodo,
    )

    for modelo in modelos:

        desempenho = (
            md.gerar_metricas_desempenho_ia(
                sessao,
                provedor=modelo.provedor,
                modelo=modelo.modelo,
                **argumentos,
            )
        )

        registros.append(
            gerar_linha_desempenho(
                desempenho,
                escopo="Modelo",
            )
        )

    return registros


def carregar_registros_relatorio(
    sessao,
    *,
    tipo: str,
    empresa_id: str,
    periodo: PeriodoMetricas,
    incluir_modelos: bool = True,
    cotacao: cm.CotacaoCambial | None = None,
    data_referencia_tarifas: date | None = None,
    meta_ms: float = md.META_PADRAO_MS,
) -> list[dict]:

    tipo = validar_tipo_relatorio(tipo)

    argumentos = {
        "empresa_id": empresa_id,
        "periodo": periodo,
    }

    if tipo == "geral":

        return gerar_registros_gerais(
            sessao,
            **argumentos,
        )

    if tipo == "usuarios":

        return gerar_registros_usuarios(
            sessao,
            **argumentos,
        )

    if tipo == "tokens":

        return gerar_registros_tokens(
            sessao,
            incluir_modelos=incluir_modelos,
            **argumentos,
        )

    if tipo == "financeiro":

        return gerar_registros_financeiros(
            sessao,
            incluir_modelos=incluir_modelos,
            cotacao=cotacao,
            data_referencia_tarifas=(
                data_referencia_tarifas
            ),
            **argumentos,
        )

    return gerar_registros_desempenho(
        sessao,
        incluir_modelos=incluir_modelos,
        meta_ms=meta_ms,
        **argumentos,
    )


def gerar_relatorio_corporativo(
    fabrica,
    *,
    tipo: str,
    empresa_id: str,
    periodo: PeriodoMetricas,
    incluir_modelos: bool = True,
    cotacao: cm.CotacaoCambial | None = None,
    data_referencia_tarifas: date | None = None,
    meta_ms: float = md.META_PADRAO_MS,
    gerado_em: datetime | None = None,
) -> ex.ArquivoMetricasCSV:
    """
    Gera um relatório corporativo completo.

    Não modifica os registros do banco.

    A autorização administrativa deve ser
    verificada antes da utilização.
    """

    tipo = validar_tipo_relatorio(tipo)

    periodo = mc.validar_periodo_metricas(
        periodo
    )

    if gerado_em is None:

        gerado_em = datetime.now(
            timezone.utc
        )

    gerado_em = ex.normalizar_data_utc(
        gerado_em
    )

    with fabrica() as sessao:

        try:

            preparar_transacao_leitura(
                sessao
            )

            empresa = validar_empresa(
                sessao,
                empresa_id,
            )

            contexto = obter_contexto_relatorio(
                empresa=empresa,
                periodo=periodo,
                gerado_em=gerado_em,
            )

            slug = empresa.slug

            registros = carregar_registros_relatorio(
                sessao,
                tipo=tipo,
                empresa_id=empresa.id,
                periodo=periodo,
                incluir_modelos=incluir_modelos,
                cotacao=cotacao,
                data_referencia_tarifas=(
                    data_referencia_tarifas
                ),
                meta_ms=meta_ms,
            )

            registros = adicionar_contexto_registros(
                registros,
                contexto,
            )

        finally:

            sessao.rollback()

    return ex.gerar_arquivo_metricas_csv(
        registros,
        tipo_relatorio=tipo,
        empresa=slug,
        periodo=obter_identificador_periodo(
            periodo
        ),
        colunas=obter_colunas_relatorio(
            tipo
        ),
        gerado_em=gerado_em,
    )


def selecionar_cotacao_exportacao(
    empresa_id: str,
) -> tuple[cm.CotacaoCambial | None, bool]:

    habilitada = st.checkbox(
        "Incluir conversão para reais",
        value=False,
        key=f"exportacao_converter_{empresa_id}",
    )

    if not habilitada:

        return None, True

    coluna_1, coluna_2 = st.columns(2)

    with coluna_1:

        valor = st.text_input(
            "Cotação em reais por dólar",
            placeholder="Exemplo: 5,50",
            key=f"exportacao_cotacao_{empresa_id}",
        )

    with coluna_2:

        referencia = st.date_input(
            "Data da cotação",
            value=date.today(),
            key=f"exportacao_data_cotacao_{empresa_id}",
        )

    fonte = st.text_input(
        "Fonte da cotação",
        value="Informação manual",
        key=f"exportacao_fonte_{empresa_id}",
    )

    if not valor.strip():

        st.info(
            "Informe a cotação para gerar "
            "o relatório em reais."
        )

        return None, False

    try:

        cotacao = cm.CotacaoCambial(
            valor=valor.strip().replace(",", "."),
            data_referencia=referencia,
            fonte=fonte,
        )

    except ValueError:

        st.error(
            "Informe uma cotação positiva "
            "e uma fonte válida."
        )

        return None, False

    return cotacao, True


def selecionar_tarifa_exportacao(
    empresa_id: str,
) -> date | None:

    simular = st.checkbox(
        "Utilizar simulação tarifária",
        value=False,
        key=f"exportacao_simulacao_{empresa_id}",
    )

    if not simular:

        st.caption(
            "Serão utilizadas as tarifas "
            "vigentes na data UTC de cada registro."
        )

        return None

    st.warning(
        "Os custos serão simulados utilizando "
        "a data de referência escolhida."
    )

    return st.date_input(
        "Data de referência tarifária",
        value=date.today(),
        key=f"exportacao_tarifa_{empresa_id}",
    )


def renderizar_download_relatorio(
    arquivo: ex.ArquivoMetricasCSV,
    *,
    empresa_id: str,
    tipo: str,
) -> None:

    st.success(
        "Relatório gerado com sucesso."
    )

    coluna_1, coluna_2, coluna_3 = st.columns(3)

    coluna_1.metric(
        "Linhas exportadas",
        arquivo.quantidade_linhas,
    )

    coluna_2.metric(
        "Colunas",
        arquivo.quantidade_colunas,
    )

    coluna_3.metric(
        "Tamanho do arquivo",
        f"{arquivo.tamanho_kib:.2f} KiB",
    )

    if not arquivo.possui_registros:

        st.info(
            "O relatório não possui registros. "
            "O arquivo contém somente os cabeçalhos."
        )

    st.download_button(
        label="Baixar relatório CSV",
        data=arquivo.conteudo,
        file_name=arquivo.nome_arquivo,
        mime=arquivo.mime,
        key=(
            f"download_metricas_"
            f"{empresa_id}_{tipo}"
        ),
        type="primary",
    )

    st.caption(
        "Formato CSV com UTF-8 BOM, "
        "separador ponto e vírgula "
        "e vírgula decimal."
    )


def renderizar_exportacao_metricas(
    fabrica,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas,
) -> None:
    """
    Renderiza a central de exportação.

    Uso administrativo local até que os
    controles de autorização estejam ativos.
    """

    st.subheader(
        "Exportação de relatórios corporativos"
    )

    st.caption(
        "Os relatórios utilizam a empresa e o "
        "período selecionados no painel."
    )

    tipo = st.selectbox(
        "Tipo de relatório",
        options=list(TIPOS_RELATORIOS),
        format_func=lambda item: (
            TIPOS_RELATORIOS[item]
        ),
        key=f"exportacao_tipo_{empresa_id}",
    )

    incluir_modelos = False

    cotacao = None

    data_referencia_tarifas = None

    meta_ms = md.META_PADRAO_MS

    configuracao_valida = True

    if tipo == "usuarios":

        st.warning(
            "Este relatório contém nomes, e-mails "
            "e indicadores individuais. "
            "Compartilhe somente com pessoas "
            "devidamente autorizadas."
        )

    if tipo in (
        "tokens",
        "financeiro",
        "desempenho",
    ):

        incluir_modelos = st.checkbox(
            "Incluir detalhamento por modelo",
            value=True,
            key=(
                f"exportacao_modelos_"
                f"{empresa_id}_{tipo}"
            ),
        )

        if incluir_modelos:

            st.caption(
                "O arquivo incluirá uma linha "
                "consolidada e linhas por modelo. "
                "Não some a linha consolidada "
                "novamente aos resultados individuais."
            )

    if tipo == "financeiro":

        st.markdown(
            "### Configuração financeira"
        )

        data_referencia_tarifas = (
            selecionar_tarifa_exportacao(
                empresa_id
            )
        )

        cotacao, configuracao_valida = (
            selecionar_cotacao_exportacao(
                empresa_id
            )
        )

        st.caption(
            "Os valores são estimativas de "
            "referência e não representam "
            "necessariamente o faturamento efetivo."
        )

    if tipo == "desempenho":

        meta_segundos = st.number_input(
            "Meta de desempenho (segundos)",
            min_value=0.1,
            max_value=300.0,
            value=5.0,
            step=0.1,
            key=f"exportacao_meta_{empresa_id}",
        )

        try:

            meta_ms = md.validar_meta_desempenho(
                meta_segundos * 1000
            )

        except md.ErroMetricasDesempenhoIA:

            configuracao_valida = False

            st.error(
                "Meta de desempenho inválida."
            )

    st.divider()

    with st.expander(
        "Visualizar campos do relatório"
    ):

        st.dataframe(
            [
                {"Campo": coluna}

                for coluna
                in obter_colunas_relatorio(tipo)
            ],
            hide_index=True,
            width="stretch",
        )

    gerar = st.button(
        "Gerar relatório",
        type="primary",
        disabled=not configuracao_valida,
        key=(
            f"exportacao_gerar_"
            f"{empresa_id}_{tipo}"
        ),
    )

    if not gerar or not configuracao_valida:

        return

    try:

        with st.spinner(
            "Gerando relatório corporativo..."
        ):

            arquivo = gerar_relatorio_corporativo(
                fabrica,
                tipo=tipo,
                empresa_id=empresa_id,
                periodo=periodo,
                incluir_modelos=incluir_modelos,
                cotacao=cotacao,
                data_referencia_tarifas=(
                    data_referencia_tarifas
                ),
                meta_ms=meta_ms,
            )

    except Exception as erro:

        LOGGER.warning(
            "Falha na exportação de métricas: %s.",
            type(erro).__name__,
        )

        st.error(
            "Não foi possível gerar o relatório. "
            "Verifique os filtros e tente novamente."
        )

        return

    renderizar_download_relatorio(
        arquivo,
        empresa_id=empresa_id,
        tipo=tipo,
    )