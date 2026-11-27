from dataclasses import dataclass

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from modelos import RegistroUtilizacaoIA

from metricas_corporativas import (
    calcular_percentual,
    validar_periodo_metricas,
)

from persistencia_utilizacao_ia import (
    validar_empresa,
    validar_usuario,
)

from periodos_metricas import (
    PeriodoMetricas,
    criar_filtro_sql,
    periodo_para_dicionario,
)


@dataclass(frozen=True)
class MetricasUtilizacaoIA:
    """Indicadores consolidados de utilização da IA."""

    empresa_id: str

    usuario_id: str | None = None

    total_chamadas: int = 0

    chamadas_sucesso: int = 0
    chamadas_erro: int = 0

    chamadas_com_metadados: int = 0
    chamadas_sem_metadados: int = 0

    chamadas_com_total_tokens: int = 0

    tokens_entrada: int = 0
    tokens_saida: int = 0
    tokens_total: int = 0
    tokens_pensamento: int = 0
    tokens_cache: int = 0

    periodo: PeriodoMetricas | None = None

    @property
    def taxa_sucesso(self) -> float:

        return calcular_percentual(
            self.chamadas_sucesso,
            self.total_chamadas,
        )

    @property
    def taxa_erros(self) -> float:

        return calcular_percentual(
            self.chamadas_erro,
            self.total_chamadas,
        )

    @property
    def cobertura_metadados(self) -> float:

        return calcular_percentual(
            self.chamadas_com_metadados,
            self.total_chamadas,
        )

    @property
    def cobertura_total_tokens(self) -> float:

        return calcular_percentual(
            self.chamadas_com_total_tokens,
            self.total_chamadas,
        )

    @property
    def media_tokens_por_chamada(self) -> float | None:

        if self.chamadas_com_total_tokens == 0:
            return None

        return round(
            self.tokens_total
            / self.chamadas_com_total_tokens,
            2,
        )


def gerar_metricas_utilizacao_ia(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None = None,
    periodo: PeriodoMetricas | None = None,
) -> MetricasUtilizacaoIA:
    """
    Consolida os registros de utilização da IA.

    As agregações são executadas diretamente
    no banco de dados.

    Os totais de tokens representam somente
    os valores conhecidos.

    A cobertura dos metadados permite identificar
    quando o consumo registrado está incompleto.

    A autorização administrativa deve ser
    verificada antes da chamada.
    """

    empresa = validar_empresa(
        sessao,
        empresa_id,
    )

    usuario = validar_usuario(
        sessao,
        empresa_id=empresa.id,
        usuario_id=usuario_id,
    )

    periodo = validar_periodo_metricas(
        periodo
    )

    registro = RegistroUtilizacaoIA

    possui_metadados = (
        registro.tokens_entrada.is_not(None)
        | registro.tokens_saida.is_not(None)
        | registro.tokens_total.is_not(None)
        | registro.tokens_pensamento.is_not(None)
        | registro.tokens_cache.is_not(None)
    )

    consulta = select(

        func.count(
            registro.id
        ).label(
            "total_chamadas"
        ),

        func.sum(
            case(
                (registro.sucesso.is_(True), 1),
                else_=0,
            )
        ).label(
            "chamadas_sucesso"
        ),

        func.sum(
            case(
                (registro.sucesso.is_(False), 1),
                else_=0,
            )
        ).label(
            "chamadas_erro"
        ),

        func.sum(
            case(
                (possui_metadados, 1),
                else_=0,
            )
        ).label(
            "chamadas_com_metadados"
        ),

        func.sum(
            case(
                (~possui_metadados, 1),
                else_=0,
            )
        ).label(
            "chamadas_sem_metadados"
        ),

        func.count(
            registro.tokens_total
        ).label(
            "chamadas_com_total_tokens"
        ),

        func.sum(
            registro.tokens_entrada
        ).label(
            "tokens_entrada"
        ),

        func.sum(
            registro.tokens_saida
        ).label(
            "tokens_saida"
        ),

        func.sum(
            registro.tokens_total
        ).label(
            "tokens_total"
        ),

        func.sum(
            registro.tokens_pensamento
        ).label(
            "tokens_pensamento"
        ),

        func.sum(
            registro.tokens_cache
        ).label(
            "tokens_cache"
        ),

    ).where(

        registro.empresa_id == empresa.id,

        criar_filtro_sql(
            registro.criado_em_utc,
            periodo,
        ),

    )

    if usuario is not None:

        consulta = consulta.where(
            registro.usuario_id == usuario.id
        )

    resultado = (
        sessao.execute(consulta)
        .mappings()
        .one()
    )

    return MetricasUtilizacaoIA(

        empresa_id=empresa.id,

        usuario_id=(
            usuario.id
            if usuario is not None
            else None
        ),

        total_chamadas=int(
            resultado["total_chamadas"] or 0
        ),

        chamadas_sucesso=int(
            resultado["chamadas_sucesso"] or 0
        ),

        chamadas_erro=int(
            resultado["chamadas_erro"] or 0
        ),

        chamadas_com_metadados=int(
            resultado["chamadas_com_metadados"] or 0
        ),

        chamadas_sem_metadados=int(
            resultado["chamadas_sem_metadados"] or 0
        ),

        chamadas_com_total_tokens=int(
            resultado["chamadas_com_total_tokens"] or 0
        ),

        tokens_entrada=int(
            resultado["tokens_entrada"] or 0
        ),

        tokens_saida=int(
            resultado["tokens_saida"] or 0
        ),

        tokens_total=int(
            resultado["tokens_total"] or 0
        ),

        tokens_pensamento=int(
            resultado["tokens_pensamento"] or 0
        ),

        tokens_cache=int(
            resultado["tokens_cache"] or 0
        ),

        periodo=periodo,
    )


def metricas_utilizacao_para_dicionario(
    metricas: MetricasUtilizacaoIA,
) -> dict:
    """Prepara as métricas para o painel."""

    return {

        "empresa_id": metricas.empresa_id,

        "usuario_id": metricas.usuario_id,

        "total_chamadas": metricas.total_chamadas,

        "chamadas_sucesso": (
            metricas.chamadas_sucesso
        ),

        "chamadas_erro": (
            metricas.chamadas_erro
        ),

        "chamadas_com_metadados": (
            metricas.chamadas_com_metadados
        ),

        "chamadas_sem_metadados": (
            metricas.chamadas_sem_metadados
        ),

        "chamadas_com_total_tokens": (
            metricas.chamadas_com_total_tokens
        ),

        "tokens_entrada": metricas.tokens_entrada,

        "tokens_saida": metricas.tokens_saida,

        "tokens_total": metricas.tokens_total,

        "tokens_pensamento": (
            metricas.tokens_pensamento
        ),

        "tokens_cache": metricas.tokens_cache,

        "taxa_sucesso": metricas.taxa_sucesso,

        "taxa_erros": metricas.taxa_erros,

        "cobertura_metadados": (
            metricas.cobertura_metadados
        ),

        "cobertura_total_tokens": (
            metricas.cobertura_total_tokens
        ),

        "media_tokens_por_chamada": (
            metricas.media_tokens_por_chamada
        ),

        "periodo": (
            periodo_para_dicionario(
                metricas.periodo
            )
            if metricas.periodo is not None
            else None
        ),
    }