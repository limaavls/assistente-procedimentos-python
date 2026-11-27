from dataclasses import dataclass
from math import ceil, isfinite, fsum

from sqlalchemy import select
from sqlalchemy.orm import Session

from modelos import RegistroUtilizacaoIA

from metricas_corporativas import (
    calcular_percentual,
    validar_periodo_metricas,
)

from persistencia_utilizacao_ia import (
    validar_empresa,
    validar_usuario,
    validar_texto,
)

from periodos_metricas import (
    PeriodoMetricas,
    criar_filtro_sql,
    periodo_para_dicionario,
)


META_PADRAO_MS = 5000.0

TAMANHO_LOTE = 500


class ErroMetricasDesempenhoIA(ValueError):
    """Erro controlado das métricas de desempenho."""


def validar_duracao_desempenho(
    duracao,
) -> float:

    if (
        isinstance(duracao, bool)
        or not isinstance(duracao, (int, float))
    ):

        raise ErroMetricasDesempenhoIA(
            "Duração inválida."
        )

    try:

        duracao = float(duracao)

    except (ValueError, OverflowError):

        raise ErroMetricasDesempenhoIA(
            "Duração inválida."
        ) from None

    if not isfinite(duracao) or duracao < 0:

        raise ErroMetricasDesempenhoIA(
            "Duração inválida."
        )

    return duracao


def validar_meta_desempenho(
    meta_ms,
) -> float:

    meta_ms = validar_duracao_desempenho(
        meta_ms
    )

    if meta_ms <= 0:

        raise ErroMetricasDesempenhoIA(
            "A meta deve ser superior a zero."
        )

    return meta_ms


def calcular_media_duracoes(
    duracoes,
) -> float | None:

    valores = tuple(
        validar_duracao_desempenho(valor)
        for valor in duracoes
    )

    if not valores:

        return None

    quantidade = len(valores)

    return round(
        fsum(
            valor / quantidade
            for valor in valores
        ),
        3,
    )


def calcular_percentil(
    duracoes,
    percentil: float,
) -> float | None:
    """
    Calcula percentil pelo método nearest rank.

    A posição corresponde ao arredondamento
    para cima de:

        percentil / 100 * quantidade

    Não realiza interpolação entre valores.
    """

    if (
        isinstance(percentil, bool)
        or not isinstance(percentil, (int, float))
        or not 0 <= percentil <= 100
    ):

        raise ErroMetricasDesempenhoIA(
            "Percentil inválido."
        )

    valores = sorted(
        validar_duracao_desempenho(valor)
        for valor in duracoes
    )

    return calcular_percentil_ordenado(
        valores,
        percentil,
    )


def calcular_percentil_ordenado(
    valores,
    percentil: float,
) -> float | None:
    """
    Calcula percentil de valores previamente
    validados e ordenados.
    """

    if not valores:

        return None

    posicao = max(
        1,
        ceil(
            percentil
            / 100
            * len(valores)
        ),
    )

    return round(
        valores[posicao - 1],
        3,
    )


def milissegundos_para_segundos(
    valor: float | None,
) -> float | None:

    if valor is None:

        return None

    return round(
        valor / 1000,
        3,
    )


@dataclass(frozen=True)
class MetricasDesempenhoIA:
    """
    Indicadores consolidados de duração
    das chamadas ao provedor de IA.

    Os tempos representam a duração da
    operação monitorada no SDK.

    Não representam o tempo completo
    da interação com o usuário.
    """

    empresa_id: str

    usuario_id: str | None = None

    provedor: str | None = None

    modelo: str | None = None

    meta_ms: float = META_PADRAO_MS

    total_chamadas: int = 0

    chamadas_sucesso: int = 0

    chamadas_erro: int = 0

    chamadas_duracao_valida: int = 0

    chamadas_duracao_invalida: int = 0

    chamadas_dentro_meta: int = 0

    chamadas_acima_meta: int = 0

    duracao_media_ms: float | None = None

    duracao_minima_ms: float | None = None

    duracao_maxima_ms: float | None = None

    p50_ms: float | None = None

    p90_ms: float | None = None

    p95_ms: float | None = None

    p99_ms: float | None = None

    duracao_media_sucesso_ms: float | None = None

    duracao_media_erro_ms: float | None = None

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
    def cobertura_duracao(self) -> float:

        return calcular_percentual(
            self.chamadas_duracao_valida,
            self.total_chamadas,
        )

    @property
    def percentual_dentro_meta(self) -> float:

        return calcular_percentual(
            self.chamadas_dentro_meta,
            self.chamadas_duracao_valida,
        )

    @property
    def percentual_acima_meta(self) -> float:

        return calcular_percentual(
            self.chamadas_acima_meta,
            self.chamadas_duracao_valida,
        )

    @property
    def duracao_media_segundos(
        self,
    ) -> float | None:

        return milissegundos_para_segundos(
            self.duracao_media_ms
        )

    @property
    def p95_segundos(self) -> float | None:

        return milissegundos_para_segundos(
            self.p95_ms
        )

    @property
    def situacao(self) -> str:

        if self.total_chamadas == 0:

            return "sem_chamadas"

        if self.chamadas_duracao_valida == 0:

            return "indisponivel"

        if self.chamadas_duracao_invalida > 0:

            return "parcial"

        return "disponivel"


def gerar_metricas_desempenho_ia(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None = None,
    provedor: str | None = None,
    modelo: str | None = None,
    periodo: PeriodoMetricas | None = None,
    meta_ms: float = META_PADRAO_MS,
) -> MetricasDesempenhoIA:
    """
    Consolida indicadores de desempenho.

    Os registros são consultados em lotes,
    sem utilizar o limite da listagem comum.

    Durações inválidas são identificadas
    e excluídas dos cálculos estatísticos.

    Chamadas com sucesso e erro participam
    dos indicadores gerais de duração.

    A autorização administrativa deve ser
    validada antes da chamada desta função.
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

    meta_ms = validar_meta_desempenho(
        meta_ms
    )

    registro = RegistroUtilizacaoIA

    consulta = select(

        registro.sucesso,

        registro.duracao_ms,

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

    if provedor is not None:

        provedor = validar_texto(
            provedor,
            campo="provedor",
            limite=40,
        )

        consulta = consulta.where(
            registro.provedor == provedor
        )

    if modelo is not None:

        modelo = validar_texto(
            modelo,
            campo="modelo",
            limite=160,
        )

        consulta = consulta.where(
            registro.modelo == modelo
        )

    consulta = consulta.execution_options(
        yield_per=TAMANHO_LOTE
    )

    total_chamadas = 0

    chamadas_sucesso = 0

    chamadas_erro = 0

    chamadas_duracao_invalida = 0

    chamadas_dentro_meta = 0

    chamadas_acima_meta = 0

    duracoes = []

    duracoes_sucesso = []

    duracoes_erro = []

    resultados = sessao.execute(
        consulta
    )

    try:

        for sucesso, duracao in resultados:

            total_chamadas += 1

            if sucesso:

                chamadas_sucesso += 1

            else:

                chamadas_erro += 1

            try:

                duracao = (
                    validar_duracao_desempenho(
                        duracao
                    )
                )

            except ErroMetricasDesempenhoIA:

                chamadas_duracao_invalida += 1

                continue

            duracoes.append(
                duracao
            )

            if sucesso:

                duracoes_sucesso.append(
                    duracao
                )

            else:

                duracoes_erro.append(
                    duracao
                )

            if duracao <= meta_ms:

                chamadas_dentro_meta += 1

            else:

                chamadas_acima_meta += 1

    finally:

        resultados.close()

    duracoes.sort()

    return MetricasDesempenhoIA(

        empresa_id=empresa.id,

        usuario_id=(
            usuario.id
            if usuario is not None
            else None
        ),

        provedor=provedor,

        modelo=modelo,

        meta_ms=meta_ms,

        total_chamadas=total_chamadas,

        chamadas_sucesso=chamadas_sucesso,

        chamadas_erro=chamadas_erro,

        chamadas_duracao_valida=len(
            duracoes
        ),

        chamadas_duracao_invalida=(
            chamadas_duracao_invalida
        ),

        chamadas_dentro_meta=(
            chamadas_dentro_meta
        ),

        chamadas_acima_meta=(
            chamadas_acima_meta
        ),

        duracao_media_ms=(
            calcular_media_duracoes(
                duracoes
            )
        ),

        duracao_minima_ms=(
            round(duracoes[0], 3)
            if duracoes
            else None
        ),

        duracao_maxima_ms=(
            round(duracoes[-1], 3)
            if duracoes
            else None
        ),

        p50_ms=calcular_percentil_ordenado(
            duracoes,
            50,
        ),

        p90_ms=calcular_percentil_ordenado(
            duracoes,
            90,
        ),

        p95_ms=calcular_percentil_ordenado(
            duracoes,
            95,
        ),

        p99_ms=calcular_percentil_ordenado(
            duracoes,
            99,
        ),

        duracao_media_sucesso_ms=(
            calcular_media_duracoes(
                duracoes_sucesso
            )
        ),

        duracao_media_erro_ms=(
            calcular_media_duracoes(
                duracoes_erro
            )
        ),

        periodo=periodo,
    )


def metricas_desempenho_para_dicionario(
    metricas: MetricasDesempenhoIA,
) -> dict:
    """
    Prepara os indicadores de desempenho
    para utilização no painel administrativo.
    """

    return {

        "empresa_id": metricas.empresa_id,

        "usuario_id": metricas.usuario_id,

        "provedor": metricas.provedor,

        "modelo": metricas.modelo,

        "meta_ms": metricas.meta_ms,

        "meta_segundos": (
            milissegundos_para_segundos(
                metricas.meta_ms
            )
        ),

        "total_chamadas": (
            metricas.total_chamadas
        ),

        "chamadas_sucesso": (
            metricas.chamadas_sucesso
        ),

        "chamadas_erro": (
            metricas.chamadas_erro
        ),

        "chamadas_duracao_valida": (
            metricas.chamadas_duracao_valida
        ),

        "chamadas_duracao_invalida": (
            metricas.chamadas_duracao_invalida
        ),

        "chamadas_dentro_meta": (
            metricas.chamadas_dentro_meta
        ),

        "chamadas_acima_meta": (
            metricas.chamadas_acima_meta
        ),

        "taxa_sucesso": (
            metricas.taxa_sucesso
        ),

        "taxa_erros": (
            metricas.taxa_erros
        ),

        "cobertura_duracao": (
            metricas.cobertura_duracao
        ),

        "percentual_dentro_meta": (
            metricas.percentual_dentro_meta
        ),

        "percentual_acima_meta": (
            metricas.percentual_acima_meta
        ),

        "duracao_media_ms": (
            metricas.duracao_media_ms
        ),

        "duracao_media_segundos": (
            metricas.duracao_media_segundos
        ),

        "duracao_minima_ms": (
            metricas.duracao_minima_ms
        ),

        "duracao_maxima_ms": (
            metricas.duracao_maxima_ms
        ),

        "p50_ms": metricas.p50_ms,

        "p90_ms": metricas.p90_ms,

        "p95_ms": metricas.p95_ms,

        "p99_ms": metricas.p99_ms,

        "p95_segundos": (
            metricas.p95_segundos
        ),

        "duracao_media_sucesso_ms": (
            metricas.duracao_media_sucesso_ms
        ),

        "duracao_media_erro_ms": (
            metricas.duracao_media_erro_ms
        ),

        "situacao": metricas.situacao,

        "periodo": (

            periodo_para_dicionario(
                metricas.periodo
            )

            if metricas.periodo is not None

            else None
        ),
    }