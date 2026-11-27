from dataclasses import dataclass

from sqlalchemy import func, select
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


CATEGORIAS_TOKENS = (
    "tokens_entrada",
    "tokens_saida",
    "tokens_total",
    "tokens_pensamento",
    "tokens_cache",
)


@dataclass(frozen=True)
class CoberturaCategoriaTokens:
    """
    Indicadores de disponibilidade de uma
    categoria específica de tokens.
    """

    categoria: str

    total_chamadas: int = 0

    chamadas_com_dados: int = 0

    tokens_conhecidos: int = 0

    @property
    def chamadas_sem_dados(self) -> int:

        return (
            self.total_chamadas
            - self.chamadas_com_dados
        )

    @property
    def cobertura_percentual(self) -> float:

        return calcular_percentual(
            self.chamadas_com_dados,
            self.total_chamadas,
        )

    @property
    def percentual_desconhecido(self) -> float:

        return calcular_percentual(
            self.chamadas_sem_dados,
            self.total_chamadas,
        )

    @property
    def cobertura_completa(self) -> bool:

        return (
            self.total_chamadas > 0
            and self.chamadas_sem_dados == 0
        )

    @property
    def possui_dados(self) -> bool:

        return self.chamadas_com_dados > 0

    @property
    def media_tokens_conhecidos(
        self,
    ) -> float | None:

        if not self.possui_dados:
            return None

        return round(
            self.tokens_conhecidos
            / self.chamadas_com_dados,
            2,
        )

    @property
    def situacao(self) -> str:

        if self.total_chamadas == 0:
            return "sem_chamadas"

        if not self.possui_dados:
            return "indisponivel"

        if self.cobertura_completa:
            return "completa"

        return "parcial"


@dataclass(frozen=True)
class CoberturaTokensIA:
    """
    Cobertura individual dos metadados
    de utilização da inteligência artificial.
    """

    empresa_id: str

    usuario_id: str | None = None

    provedor: str | None = None

    modelo: str | None = None

    total_chamadas: int = 0

    chamadas_com_todas_categorias: int = 0

    categorias: tuple[
        CoberturaCategoriaTokens, ...
    ] = ()

    periodo: PeriodoMetricas | None = None

    @property
    def chamadas_com_categorias_ausentes(
        self,
    ) -> int:

        return (
            self.total_chamadas
            - self.chamadas_com_todas_categorias
        )

    @property
    def cobertura_integral(self) -> float:

        return calcular_percentual(
            self.chamadas_com_todas_categorias,
            self.total_chamadas,
        )

    @property
    def cobertura_completa(self) -> bool:

        return (
            self.total_chamadas > 0
            and self.chamadas_com_categorias_ausentes == 0
        )

    def obter_categoria(
        self,
        categoria: str,
    ) -> CoberturaCategoriaTokens:

        for item in self.categorias:

            if item.categoria == categoria:

                return item

        raise ValueError(
            "Categoria de tokens não reconhecida."
        )


def gerar_cobertura_tokens_ia(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None = None,
    provedor: str | None = None,
    modelo: str | None = None,
    periodo: PeriodoMetricas | None = None,
) -> CoberturaTokensIA:
    """
    Calcula a disponibilidade dos metadados
    para cada categoria de tokens.

    Os valores nulos são considerados
    informações desconhecidas.

    Zero tokens é considerado um valor
    conhecido e válido.

    Os filtros respeitam empresa, usuário,
    provedor, modelo e período.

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

    if provedor is not None:

        provedor = validar_texto(
            provedor,
            campo="provedor",
            limite=40,
        )

    if modelo is not None:

        modelo = validar_texto(
            modelo,
            campo="modelo",
            limite=160,
        )

    todas_categorias_presentes = (

        registro.tokens_entrada.is_not(None)

        & registro.tokens_saida.is_not(None)

        & registro.tokens_total.is_not(None)

        & registro.tokens_pensamento.is_not(None)

        & registro.tokens_cache.is_not(None)
    )

    colunas = [

        func.count(
            registro.id
        ).label(
            "total_chamadas"
        ),

        func.count(
            registro.id
        ).filter(
            todas_categorias_presentes
        ).label(
            "chamadas_com_todas_categorias"
        ),
    ]

    for categoria in CATEGORIAS_TOKENS:

        coluna = getattr(
            registro,
            categoria,
        )

        colunas.append(

            func.count(
                coluna
            ).label(
                f"{categoria}_quantidade"
            )
        )

        colunas.append(

            func.sum(
                coluna
            ).label(
                f"{categoria}_soma"
            )
        )

    consulta = select(
        *colunas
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

        consulta = consulta.where(
            registro.provedor == provedor
        )

    if modelo is not None:

        consulta = consulta.where(
            registro.modelo == modelo
        )

    resultado = (
        sessao.execute(consulta)
        .mappings()
        .one()
    )

    total_chamadas = int(
        resultado["total_chamadas"] or 0
    )

    categorias = []

    for categoria in CATEGORIAS_TOKENS:

        cobertura = CoberturaCategoriaTokens(

            categoria=categoria,

            total_chamadas=total_chamadas,

            chamadas_com_dados=int(
                resultado[
                    f"{categoria}_quantidade"
                ] or 0
            ),

            tokens_conhecidos=int(
                resultado[
                    f"{categoria}_soma"
                ] or 0
            ),
        )

        categorias.append(
            cobertura
        )

    return CoberturaTokensIA(

        empresa_id=empresa.id,

        usuario_id=(
            usuario.id
            if usuario is not None
            else None
        ),

        provedor=provedor,

        modelo=modelo,

        total_chamadas=total_chamadas,

        chamadas_com_todas_categorias=int(
            resultado[
                "chamadas_com_todas_categorias"
            ] or 0
        ),

        categorias=tuple(categorias),

        periodo=periodo,
    )


def cobertura_categoria_para_dicionario(
    categoria: CoberturaCategoriaTokens,
) -> dict:
    """
    Converte a cobertura de uma categoria
    para utilização no painel administrativo.
    """

    return {

        "categoria": categoria.categoria,

        "total_chamadas": (
            categoria.total_chamadas
        ),

        "chamadas_com_dados": (
            categoria.chamadas_com_dados
        ),

        "chamadas_sem_dados": (
            categoria.chamadas_sem_dados
        ),

        "tokens_conhecidos": (
            categoria.tokens_conhecidos
        ),

        "cobertura_percentual": (
            categoria.cobertura_percentual
        ),

        "percentual_desconhecido": (
            categoria.percentual_desconhecido
        ),

        "cobertura_completa": (
            categoria.cobertura_completa
        ),

        "possui_dados": (
            categoria.possui_dados
        ),

        "media_tokens_conhecidos": (
            categoria.media_tokens_conhecidos
        ),

        "situacao": (
            categoria.situacao
        ),
    }


def cobertura_tokens_para_dicionario(
    cobertura: CoberturaTokensIA,
) -> dict:

    return {

        "empresa_id": cobertura.empresa_id,

        "usuario_id": cobertura.usuario_id,

        "provedor": cobertura.provedor,

        "modelo": cobertura.modelo,

        "total_chamadas": (
            cobertura.total_chamadas
        ),

        "chamadas_com_todas_categorias": (
            cobertura.chamadas_com_todas_categorias
        ),

        "chamadas_com_categorias_ausentes": (
            cobertura.chamadas_com_categorias_ausentes
        ),

        "cobertura_integral": (
            cobertura.cobertura_integral
        ),

        "cobertura_completa": (
            cobertura.cobertura_completa
        ),

        "categorias": [

            cobertura_categoria_para_dicionario(
                categoria
            )

            for categoria
            in cobertura.categorias
        ],

        "periodo": (

            periodo_para_dicionario(
                cobertura.periodo
            )

            if cobertura.periodo is not None

            else None
        ),
    }


def cobertura_tokens_para_tabela(
    cobertura: CoberturaTokensIA,
) -> list[dict]:

    return [

        cobertura_categoria_para_dicionario(
            categoria
        )

        for categoria
        in cobertura.categorias
    ]