from dataclasses import dataclass
from datetime import (
    date,
    datetime,
    time,
    timedelta,
    timezone,
    tzinfo,
)

from sqlalchemy import and_, true


class ErroPeriodoMetricas(ValueError):
    """Erro controlado dos períodos de métricas."""


FUSO_PADRAO = timezone(
    timedelta(hours=-3)
)


PERIODOS_VALIDOS = (
    "hoje",
    "ontem",
    "ultimos_7_dias",
    "ultimos_30_dias",
    "ultimos_90_dias",
    "mes_atual",
    "mes_anterior",
    "personalizado",
    "todo_historico",
)


ROTULOS_PERIODOS = {
    "hoje": "Hoje",
    "ontem": "Ontem",
    "ultimos_7_dias": "Últimos 7 dias",
    "ultimos_30_dias": "Últimos 30 dias",
    "ultimos_90_dias": "Últimos 90 dias",
    "mes_atual": "Mês atual",
    "mes_anterior": "Mês anterior",
    "personalizado": "Período personalizado",
    "todo_historico": "Todo o histórico",
}


@dataclass(frozen=True)
class PeriodoMetricas:
    """
    Intervalo utilizado para consultar métricas.

    As datas locais são inclusivas.

    O início UTC é inclusivo e o fim UTC
    é exclusivo.
    """

    identificador: str
    rotulo: str

    data_inicio: date | None = None
    data_fim: date | None = None

    inicio_utc: datetime | None = None
    fim_utc: datetime | None = None

    @property
    def possui_limite(self) -> bool:
        return (
            self.inicio_utc is not None
            or self.fim_utc is not None
        )

    @property
    def quantidade_dias(self) -> int | None:
        if (
            self.data_inicio is None
            or self.data_fim is None
        ):
            return None

        return (
            self.data_fim
            - self.data_inicio
        ).days + 1


def validar_identificador_periodo(
    identificador: str,
) -> str:

    if not isinstance(
        identificador,
        str,
    ):
        raise ErroPeriodoMetricas(
            "Período inválido."
        )

    identificador = (
        identificador.strip().casefold()
    )

    if identificador not in PERIODOS_VALIDOS:
        raise ErroPeriodoMetricas(
            "Período não reconhecido."
        )

    return identificador


def validar_datas(
    data_inicio: date,
    data_fim: date,
) -> None:

    if (
        not isinstance(data_inicio, date)
        or isinstance(data_inicio, datetime)
        or not isinstance(data_fim, date)
        or isinstance(data_fim, datetime)
    ):
        raise ErroPeriodoMetricas(
            "As datas inicial e final são obrigatórias."
        )

    if data_inicio > data_fim:
        raise ErroPeriodoMetricas(
            "A data inicial não pode ser "
            "posterior à data final."
        )


def obter_data_atual(
    *,
    referencia: datetime | None = None,
    fuso: tzinfo = FUSO_PADRAO,
) -> date:

    if referencia is None:
        referencia = datetime.now(
            timezone.utc
        )

    if (
        not isinstance(referencia, datetime)
        or referencia.tzinfo is None
        or referencia.utcoffset() is None
    ):
        raise ErroPeriodoMetricas(
            "A referência precisa possuir "
            "informação de fuso horário."
        )

    return referencia.astimezone(
        fuso
    ).date()


def converter_inicio_para_utc(
    data_inicio: date,
    *,
    fuso: tzinfo = FUSO_PADRAO,
) -> datetime:

    inicio_local = datetime.combine(
        data_inicio,
        time.min,
        tzinfo=fuso,
    )

    return inicio_local.astimezone(
        timezone.utc
    )


def converter_fim_para_utc(
    data_fim: date,
    *,
    fuso: tzinfo = FUSO_PADRAO,
) -> datetime:
    """
    Converte o limite final para UTC.

    Utiliza o início do dia seguinte para
    incluir todos os eventos do último dia.
    """

    dia_seguinte = (
        data_fim + timedelta(days=1)
    )

    fim_local = datetime.combine(
        dia_seguinte,
        time.min,
        tzinfo=fuso,
    )

    return fim_local.astimezone(
        timezone.utc
    )


def montar_periodo(
    identificador: str,
    data_inicio: date,
    data_fim: date,
    *,
    fuso: tzinfo = FUSO_PADRAO,
) -> PeriodoMetricas:

    identificador = (
        validar_identificador_periodo(
            identificador
        )
    )

    validar_datas(
        data_inicio,
        data_fim,
    )

    return PeriodoMetricas(
        identificador=identificador,
        rotulo=ROTULOS_PERIODOS[
            identificador
        ],
        data_inicio=data_inicio,
        data_fim=data_fim,
        inicio_utc=(
            converter_inicio_para_utc(
                data_inicio,
                fuso=fuso,
            )
        ),
        fim_utc=(
            converter_fim_para_utc(
                data_fim,
                fuso=fuso,
            )
        ),
    )


def resolver_periodo(
    identificador: str,
    *,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    referencia: datetime | None = None,
    fuso: tzinfo = FUSO_PADRAO,
) -> PeriodoMetricas:

    identificador = (
        validar_identificador_periodo(
            identificador
        )
    )

    if identificador == "todo_historico":
        return PeriodoMetricas(
            identificador=identificador,
            rotulo=ROTULOS_PERIODOS[
                identificador
            ],
        )

    hoje = obter_data_atual(
        referencia=referencia,
        fuso=fuso,
    )

    if identificador == "hoje":
        inicio = hoje
        fim = hoje

    elif identificador == "ontem":
        inicio = hoje - timedelta(days=1)
        fim = inicio

    elif identificador == "ultimos_7_dias":
        inicio = hoje - timedelta(days=6)
        fim = hoje

    elif identificador == "ultimos_30_dias":
        inicio = hoje - timedelta(days=29)
        fim = hoje

    elif identificador == "ultimos_90_dias":
        inicio = hoje - timedelta(days=89)
        fim = hoje

    elif identificador == "mes_atual":
        inicio = hoje.replace(day=1)
        fim = hoje

    elif identificador == "mes_anterior":
        primeiro_dia_mes_atual = (
            hoje.replace(day=1)
        )

        fim = (
            primeiro_dia_mes_atual
            - timedelta(days=1)
        )

        inicio = fim.replace(day=1)

    elif identificador == "personalizado":

        if (
            data_inicio is None
            or data_fim is None
        ):
            raise ErroPeriodoMetricas(
                "Informe as datas inicial e final "
                "do período personalizado."
            )

        inicio = data_inicio
        fim = data_fim

    else:
        raise ErroPeriodoMetricas(
            "Não foi possível resolver o período."
        )

    return montar_periodo(
        identificador,
        inicio,
        fim,
        fuso=fuso,
    )


def criar_filtro_sql(
    coluna_data,
    periodo: PeriodoMetricas,
):
    """
    Cria uma condição SQLAlchemy reutilizável.

    O limite inicial é inclusivo.

    O limite final é exclusivo, evitando
    duplicidade de eventos entre períodos.
    """

    if not isinstance(
        periodo,
        PeriodoMetricas,
    ):
        raise ErroPeriodoMetricas(
            "Objeto de período inválido."
        )

    condicoes = []

    if periodo.inicio_utc is not None:
        condicoes.append(
            coluna_data >= periodo.inicio_utc
        )

    if periodo.fim_utc is not None:
        condicoes.append(
            coluna_data < periodo.fim_utc
        )

    if not condicoes:
        return true()

    return and_(
        *condicoes
    )


def periodo_para_dicionario(
    periodo: PeriodoMetricas,
) -> dict:

    return {
        "identificador": (
            periodo.identificador
        ),

        "rotulo": periodo.rotulo,

        "data_inicio": (
            periodo.data_inicio.isoformat()
            if periodo.data_inicio
            else None
        ),

        "data_fim": (
            periodo.data_fim.isoformat()
            if periodo.data_fim
            else None
        ),

        "inicio_utc": (
            periodo.inicio_utc.isoformat()
            if periodo.inicio_utc
            else None
        ),

        "fim_utc": (
            periodo.fim_utc.isoformat()
            if periodo.fim_utc
            else None
        ),

        "quantidade_dias": (
            periodo.quantidade_dias
        ),

        "possui_limite": (
            periodo.possui_limite
        ),
    }