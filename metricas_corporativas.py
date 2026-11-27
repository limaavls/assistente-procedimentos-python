from dataclasses import dataclass

from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from modelos import (
    Empresa,
    RegistroAuditoria,
)

from periodos_metricas import (
    PeriodoMetricas,
    criar_filtro_sql,
    resolver_periodo,
    periodo_para_dicionario,
)


class ErroMetricasCorporativas(ValueError):
    """Erro controlado das métricas corporativas."""


EVENTOS_CONSULTA = (
    "consulta",
    "consulta_sem_evidencia",
    "erro_consulta",
)


@dataclass(frozen=True)
class MetricasEmpresa:
    """
    Indicadores de utilização de uma empresa.

    Os dados são calculados a partir dos registros
    de auditoria existentes no banco corporativo.
    """

    empresa_id: str

    total_eventos: int = 0
    total_consultas: int = 0
    consultas_respondidas: int = 0
    consultas_sem_evidencia: int = 0
    erros_consulta: int = 0

    consultas_com_ia: int = 0
    consultas_sem_ia: int = 0
    consultas_uso_ia_desconhecido: int = 0

    usuarios_ativos: int = 0
    total_logins: int = 0
    total_logouts: int = 0

    periodo: PeriodoMetricas | None = None

    @property
    def taxa_sucesso(self) -> float:
        return calcular_percentual(
            self.consultas_respondidas,
            self.total_consultas,
        )

    @property
    def taxa_sem_evidencia(self) -> float:
        return calcular_percentual(
            self.consultas_sem_evidencia,
            self.total_consultas,
        )

    @property
    def taxa_erros(self) -> float:
        return calcular_percentual(
            self.erros_consulta,
            self.total_consultas,
        )

    @property
    def taxa_utilizacao_ia(self) -> float:
        return calcular_percentual(
            self.consultas_com_ia,
            self.total_consultas,
        )


def calcular_percentual(
    quantidade: int,
    total: int,
) -> float:
    """Calcula percentual evitando divisão por zero."""

    if total <= 0:
        return 0.0

    return round(
        (quantidade / total) * 100,
        2,
    )


def validar_empresa(
    sessao: Session,
    empresa_id: str,
) -> Empresa:
    """Confirma que a empresa informada existe."""

    if (
        not isinstance(empresa_id, str)
        or not empresa_id.strip()
    ):
        raise ErroMetricasCorporativas(
            "O identificador da empresa é obrigatório."
        )

    empresa = sessao.get(
        Empresa,
        empresa_id.strip(),
    )

    if empresa is None:
        raise ErroMetricasCorporativas(
            "Empresa não encontrada."
        )

    return empresa


def validar_periodo_metricas(
    periodo: PeriodoMetricas | None,
) -> PeriodoMetricas:
    """
    Valida o período utilizado nas métricas.

    Quando nenhum período é informado,
    mantém o comportamento anterior:
    consulta todo o histórico.
    """

    if periodo is None:
        return resolver_periodo(
            "todo_historico"
        )

    if not isinstance(
        periodo,
        PeriodoMetricas,
    ):
        raise ErroMetricasCorporativas(
            "Período de métricas inválido."
        )

    return periodo


def gerar_metricas_empresa(
    sessao: Session,
    *,
    empresa_id: str,
    periodo: PeriodoMetricas | None = None,
) -> MetricasEmpresa:
    """
    Calcula métricas utilizando agregações SQL.

    Todos os indicadores são limitados:
    - à empresa informada;
    - ao período selecionado.

    Quando nenhum período é informado,
    utiliza todo o histórico.

    A função não altera os registros de auditoria.

    A autorização administrativa deve ser
    verificada antes da chamada pela interface.
    """

    empresa = validar_empresa(
        sessao,
        empresa_id,
    )

    empresa_id = empresa.id

    periodo = validar_periodo_metricas(
        periodo
    )

    registro = RegistroAuditoria

    eh_consulta = registro.evento.in_(
        EVENTOS_CONSULTA
    )

    consulta = select(

        func.count(
            registro.id
        ).label(
            "total_eventos"
        ),

        func.sum(
            case(
                (eh_consulta, 1),
                else_=0,
            )
        ).label(
            "total_consultas"
        ),

        func.sum(
            case(
                (
                    (registro.evento == "consulta")
                    & (
                        registro.status_resposta
                        == "respondida"
                    ),
                    1,
                ),
                else_=0,
            )
        ).label(
            "consultas_respondidas"
        ),

        func.sum(
            case(
                (
                    registro.evento
                    == "consulta_sem_evidencia",
                    1,
                ),
                else_=0,
            )
        ).label(
            "consultas_sem_evidencia"
        ),

        func.sum(
            case(
                (
                    registro.evento
                    == "erro_consulta",
                    1,
                ),
                else_=0,
            )
        ).label(
            "erros_consulta"
        ),

        func.sum(
            case(
                (
                    eh_consulta
                    & registro.consultou_ia.is_(True),
                    1,
                ),
                else_=0,
            )
        ).label(
            "consultas_com_ia"
        ),

        func.sum(
            case(
                (
                    eh_consulta
                    & registro.consultou_ia.is_(False),
                    1,
                ),
                else_=0,
            )
        ).label(
            "consultas_sem_ia"
        ),

        func.sum(
            case(
                (
                    eh_consulta
                    & registro.consultou_ia.is_(None),
                    1,
                ),
                else_=0,
            )
        ).label(
            "consultas_uso_ia_desconhecido"
        ),

        func.count(
            distinct(
                case(
                    (
                        eh_consulta,
                        registro.usuario_id,
                    ),
                    else_=None,
                )
            )
        ).label(
            "usuarios_ativos"
        ),

        func.sum(
            case(
                (
                    registro.evento == "login",
                    1,
                ),
                else_=0,
            )
        ).label(
            "total_logins"
        ),

        func.sum(
            case(
                (
                    registro.evento == "logout",
                    1,
                ),
                else_=0,
            )
        ).label(
            "total_logouts"
        ),

    ).where(

        registro.empresa_id == empresa_id,

        criar_filtro_sql(
            registro.criado_em_utc,
            periodo,
        ),

    )

    resultado = (
        sessao.execute(consulta)
        .mappings()
        .one()
    )

    return MetricasEmpresa(

        empresa_id=empresa_id,

        total_eventos=int(
            resultado["total_eventos"] or 0
        ),

        total_consultas=int(
            resultado["total_consultas"] or 0
        ),

        consultas_respondidas=int(
            resultado["consultas_respondidas"] or 0
        ),

        consultas_sem_evidencia=int(
            resultado["consultas_sem_evidencia"] or 0
        ),

        erros_consulta=int(
            resultado["erros_consulta"] or 0
        ),

        consultas_com_ia=int(
            resultado["consultas_com_ia"] or 0
        ),

        consultas_sem_ia=int(
            resultado["consultas_sem_ia"] or 0
        ),

        consultas_uso_ia_desconhecido=int(
            resultado[
                "consultas_uso_ia_desconhecido"
            ] or 0
        ),

        usuarios_ativos=int(
            resultado["usuarios_ativos"] or 0
        ),

        total_logins=int(
            resultado["total_logins"] or 0
        ),

        total_logouts=int(
            resultado["total_logouts"] or 0
        ),

        periodo=periodo,

    )


def metricas_para_dicionario(
    metricas: MetricasEmpresa,
) -> dict:
    """
    Converte as métricas para um formato
    adequado ao painel administrativo.
    """

    return {

        "empresa_id": (
            metricas.empresa_id
        ),

        "total_eventos": (
            metricas.total_eventos
        ),

        "total_consultas": (
            metricas.total_consultas
        ),

        "consultas_respondidas": (
            metricas.consultas_respondidas
        ),

        "consultas_sem_evidencia": (
            metricas.consultas_sem_evidencia
        ),

        "erros_consulta": (
            metricas.erros_consulta
        ),

        "consultas_com_ia": (
            metricas.consultas_com_ia
        ),

        "consultas_sem_ia": (
            metricas.consultas_sem_ia
        ),

        "consultas_uso_ia_desconhecido": (
            metricas.consultas_uso_ia_desconhecido
        ),

        "usuarios_ativos": (
            metricas.usuarios_ativos
        ),

        "total_logins": (
            metricas.total_logins
        ),

        "total_logouts": (
            metricas.total_logouts
        ),

        "taxa_sucesso": (
            metricas.taxa_sucesso
        ),

        "taxa_sem_evidencia": (
            metricas.taxa_sem_evidencia
        ),

        "taxa_erros": (
            metricas.taxa_erros
        ),

        "taxa_utilizacao_ia": (
            metricas.taxa_utilizacao_ia
        ),

        "periodo": (
            periodo_para_dicionario(
                metricas.periodo
            )
            if metricas.periodo is not None
            else None
        ),

    }