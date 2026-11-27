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
class MetricasModeloIA:
    """
    Indicadores consolidados de utilização
    de um provedor e modelo de IA.
    """

    empresa_id: str

    provedor: str

    modelo: str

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

    participacao_chamadas: float = 0.0

    participacao_tokens: float = 0.0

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
    def media_tokens_por_chamada(
        self,
    ) -> float | None:

        if self.chamadas_com_total_tokens == 0:
            return None

        return round(
            self.tokens_total
            / self.chamadas_com_total_tokens,
            2,
        )


def gerar_metricas_modelos_ia(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None = None,
    periodo: PeriodoMetricas | None = None,
) -> tuple[MetricasModeloIA, ...]:
    """
    Consolida os registros de utilização da IA
    agrupando por provedor e modelo.

    Os filtros respeitam a empresa, o usuário
    e o período selecionado.

    As agregações são executadas diretamente
    no banco de dados.

    Os valores de tokens representam apenas
    o consumo conhecido.

    A autorização administrativa deve ser
    verificada antes da chamada desta função.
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

        registro.provedor.label(
            "provedor"
        ),

        registro.modelo.label(
            "modelo"
        ),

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

    consulta = consulta.group_by(

        registro.provedor,

        registro.modelo,

    ).order_by(

        func.count(
            registro.id
        ).desc(),

        registro.provedor.asc(),

        registro.modelo.asc(),
    )

    registros = (
        sessao.execute(consulta)
        .mappings()
        .all()
    )

    total_chamadas_geral = sum(

        int(item["total_chamadas"] or 0)

        for item in registros
    )

    total_tokens_geral = sum(

        int(item["tokens_total"] or 0)

        for item in registros
    )

    resultado = []

    for item in registros:

        total_chamadas = int(
            item["total_chamadas"] or 0
        )

        tokens_total = int(
            item["tokens_total"] or 0
        )

        metricas = MetricasModeloIA(

            empresa_id=empresa.id,

            usuario_id=(
                usuario.id
                if usuario is not None
                else None
            ),

            provedor=item["provedor"],

            modelo=item["modelo"],

            total_chamadas=total_chamadas,

            chamadas_sucesso=int(
                item["chamadas_sucesso"] or 0
            ),

            chamadas_erro=int(
                item["chamadas_erro"] or 0
            ),

            chamadas_com_metadados=int(
                item["chamadas_com_metadados"] or 0
            ),

            chamadas_sem_metadados=int(
                item["chamadas_sem_metadados"] or 0
            ),

            chamadas_com_total_tokens=int(
                item["chamadas_com_total_tokens"] or 0
            ),

            tokens_entrada=int(
                item["tokens_entrada"] or 0
            ),

            tokens_saida=int(
                item["tokens_saida"] or 0
            ),

            tokens_total=tokens_total,

            tokens_pensamento=int(
                item["tokens_pensamento"] or 0
            ),

            tokens_cache=int(
                item["tokens_cache"] or 0
            ),

            participacao_chamadas=(
                calcular_percentual(
                    total_chamadas,
                    total_chamadas_geral,
                )
            ),

            participacao_tokens=(
                calcular_percentual(
                    tokens_total,
                    total_tokens_geral,
                )
            ),

            periodo=periodo,
        )

        resultado.append(
            metricas
        )

    return tuple(resultado)


def metricas_modelo_para_dicionario(
    metricas: MetricasModeloIA,
) -> dict:
    """
    Converte as métricas individuais de
    um modelo para o painel administrativo.
    """

    return {

        "empresa_id": metricas.empresa_id,

        "usuario_id": metricas.usuario_id,

        "provedor": metricas.provedor,

        "modelo": metricas.modelo,

        "total_chamadas": (
            metricas.total_chamadas
        ),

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

        "tokens_entrada": (
            metricas.tokens_entrada
        ),

        "tokens_saida": (
            metricas.tokens_saida
        ),

        "tokens_total": (
            metricas.tokens_total
        ),

        "tokens_pensamento": (
            metricas.tokens_pensamento
        ),

        "tokens_cache": (
            metricas.tokens_cache
        ),

        "taxa_sucesso": (
            metricas.taxa_sucesso
        ),

        "taxa_erros": (
            metricas.taxa_erros
        ),

        "cobertura_metadados": (
            metricas.cobertura_metadados
        ),

        "cobertura_total_tokens": (
            metricas.cobertura_total_tokens
        ),

        "media_tokens_por_chamada": (
            metricas.media_tokens_por_chamada
        ),

        "participacao_chamadas": (
            metricas.participacao_chamadas
        ),

        "participacao_tokens": (
            metricas.participacao_tokens
        ),

        "periodo": (
            periodo_para_dicionario(
                metricas.periodo
            )
            if metricas.periodo is not None
            else None
        ),
    }


def metricas_modelos_para_tabela(
    metricas: tuple[MetricasModeloIA, ...],
) -> list[dict]:
    """
    Converte os indicadores agrupados
    em linhas para tabelas e gráficos.
    """

    return [

        metricas_modelo_para_dicionario(item)

        for item in metricas
    ]