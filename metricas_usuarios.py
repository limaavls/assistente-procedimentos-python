from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from metricas_corporativas import (
    EVENTOS_CONSULTA,
    calcular_percentual,
    validar_empresa,
    validar_periodo_metricas,
)

from periodos_metricas import (
    PeriodoMetricas,
    criar_filtro_sql,
    periodo_para_dicionario,
)

from modelos import RegistroAuditoria, Usuario


@dataclass(frozen=True)
class MetricasUsuario:
    """Indicadores individuais de utilização."""

    usuario_id: str
    empresa_id: str
    nome: str
    email: str
    perfil: str
    ativo: bool

    total_consultas: int = 0
    consultas_respondidas: int = 0
    consultas_sem_evidencia: int = 0
    erros_consulta: int = 0
    consultas_com_ia: int = 0
    consultas_sem_ia: int = 0
    consultas_uso_ia_desconhecido: int = 0
    total_logins: int = 0
    total_logouts: int = 0

    ultima_atividade: datetime | None = None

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


def gerar_metricas_usuarios(
    sessao: Session,
    *,
    empresa_id: str,
    somente_ativos: bool = False,
    periodo: PeriodoMetricas | None = None,
) -> tuple[MetricasUsuario, ...]:
    """
    Calcula as métricas individuais dos usuários
    pertencentes à empresa informada.

    Todos os eventos são limitados ao período
    selecionado.

    Quando nenhum período é informado, utiliza
    todo o histórico.

    Inclui usuários sem atividade registrada,
    inclusive aqueles que não realizaram
    consultas durante o período selecionado.

    A autorização administrativa deve ser
    verificada antes da chamada desta função.

    Nenhum conteúdo de perguntas ou documentos
    é carregado para calcular os indicadores.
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

    filtro_periodo = criar_filtro_sql(
        registro.criado_em_utc,
        periodo,
    )

    consulta = select(
        Usuario.id.label("usuario_id"),
        Usuario.empresa_id,
        Usuario.nome,
        Usuario.email,
        Usuario.perfil,
        Usuario.ativo,

        func.sum(
            case(
                (eh_consulta, 1),
                else_=0,
            )
        ).label("total_consultas"),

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
        ).label("consultas_respondidas"),

        func.sum(
            case(
                (
                    registro.evento
                    == "consulta_sem_evidencia",
                    1,
                ),
                else_=0,
            )
        ).label("consultas_sem_evidencia"),

        func.sum(
            case(
                (
                    registro.evento == "erro_consulta",
                    1,
                ),
                else_=0,
            )
        ).label("erros_consulta"),

        func.sum(
            case(
                (
                    eh_consulta
                    & registro.consultou_ia.is_(True),
                    1,
                ),
                else_=0,
            )
        ).label("consultas_com_ia"),

        func.sum(
            case(
                (
                    eh_consulta
                    & registro.consultou_ia.is_(False),
                    1,
                ),
                else_=0,
            )
        ).label("consultas_sem_ia"),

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

        func.sum(
            case(
                (registro.evento == "login", 1),
                else_=0,
            )
        ).label("total_logins"),

        func.sum(
            case(
                (registro.evento == "logout", 1),
                else_=0,
            )
        ).label("total_logouts"),

        func.max(
            registro.criado_em_utc
        ).label("ultima_atividade"),

    ).select_from(
        Usuario

    ).outerjoin(
        RegistroAuditoria,
        and_(
            registro.usuario_id == Usuario.id,
            registro.empresa_id == Usuario.empresa_id,
            filtro_periodo,
        ),

    ).where(
        Usuario.empresa_id == empresa_id

    ).group_by(
        Usuario.id,
        Usuario.empresa_id,
        Usuario.nome,
        Usuario.email,
        Usuario.perfil,
        Usuario.ativo,
    )

    if somente_ativos:
        consulta = consulta.where(
            Usuario.ativo.is_(True)
        )

    consulta = consulta.order_by(
        func.sum(
            case(
                (eh_consulta, 1),
                else_=0,
            )
        ).desc(),
        Usuario.nome.asc(),
        Usuario.id.asc(),
    )

    registros = (
        sessao.execute(consulta)
        .mappings()
        .all()
    )

    resultado = []

    for item in registros:

        metricas = MetricasUsuario(
            usuario_id=item["usuario_id"],
            empresa_id=item["empresa_id"],
            nome=item["nome"],
            email=item["email"],
            perfil=item["perfil"],
            ativo=item["ativo"],

            total_consultas=int(
                item["total_consultas"] or 0
            ),

            consultas_respondidas=int(
                item["consultas_respondidas"] or 0
            ),

            consultas_sem_evidencia=int(
                item["consultas_sem_evidencia"] or 0
            ),

            erros_consulta=int(
                item["erros_consulta"] or 0
            ),

            consultas_com_ia=int(
                item["consultas_com_ia"] or 0
            ),

            consultas_sem_ia=int(
                item["consultas_sem_ia"] or 0
            ),

            consultas_uso_ia_desconhecido=int(
                item[
                    "consultas_uso_ia_desconhecido"
                ] or 0
            ),

            total_logins=int(
                item["total_logins"] or 0
            ),

            total_logouts=int(
                item["total_logouts"] or 0
            ),

            ultima_atividade=(
                item["ultima_atividade"]
            ),

            periodo=periodo,
        )

        resultado.append(metricas)

    return tuple(resultado)


def metricas_usuario_para_dicionario(
    metricas: MetricasUsuario,
) -> dict:
    """Prepara os indicadores para o painel."""

    return {
        "usuario_id": metricas.usuario_id,
        "empresa_id": metricas.empresa_id,
        "nome": metricas.nome,
        "email": metricas.email,
        "perfil": metricas.perfil,
        "ativo": metricas.ativo,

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

        "total_logins": metricas.total_logins,
        "total_logouts": metricas.total_logouts,

        "taxa_sucesso": metricas.taxa_sucesso,

        "taxa_sem_evidencia": (
            metricas.taxa_sem_evidencia
        ),

        "taxa_erros": metricas.taxa_erros,

        "taxa_utilizacao_ia": (
            metricas.taxa_utilizacao_ia
        ),

        "ultima_atividade": (
            metricas.ultima_atividade.isoformat()
            if metricas.ultima_atividade
            else None
        ),

        "periodo": (
            periodo_para_dicionario(
                metricas.periodo
            )
            if metricas.periodo is not None
            else None
        ),
    }


def metricas_usuarios_para_tabela(
    metricas: tuple[MetricasUsuario, ...],
) -> list[dict]:
    """Converte os indicadores em linhas."""

    return [
        metricas_usuario_para_dicionario(item)
        for item in metricas
    ]