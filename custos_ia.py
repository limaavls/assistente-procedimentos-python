from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext

from monitoramento_ia import (
    ConsumoTokens,
    RegistroChamadaIA,
)

from tarifas_ia import (
    TarifaModeloIA,
    TOKENS_POR_UNIDADE,
    localizar_tarifa,
)


class ErroCustosIA(ValueError):
    """Erro controlado do cálculo de custos da IA."""


ZERO = Decimal("0")


@dataclass(frozen=True)
class CustoChamadaIA:
    """
    Estimativa financeira de uma chamada à IA.

    Os valores são expressos em dólares americanos.

    None representa custo indeterminado.

    O resultado não representa necessariamente
    o valor efetivamente faturado pelo provedor.
    """

    provedor: str

    modelo: str

    data_referencia: date

    tarifa: TarifaModeloIA | None = None

    custo_entrada: Decimal | None = None

    custo_saida: Decimal | None = None

    custo_pensamento: Decimal | None = None

    custo_cache: Decimal | None = None

    custo_total_usd: Decimal | None = None

    motivos: tuple[str, ...] = ()

    @property
    def possui_tarifa(self) -> bool:

        return self.tarifa is not None

    @property
    def custo_determinado(self) -> bool:

        return self.custo_total_usd is not None

    @property
    def situacao(self) -> str:

        if not self.possui_tarifa:
            return "sem_tarifa"

        if not self.custo_determinado:
            return "indeterminado"

        return "estimado"


def validar_tokens_custo(
    quantidade: int | None,
    campo: str,
) -> int | None:
    """Valida a quantidade de tokens informada."""

    if quantidade is None:
        return None

    if (
        isinstance(quantidade, bool)
        or not isinstance(quantidade, int)
        or quantidade < 0
    ):

        raise ErroCustosIA(
            f"Quantidade inválida de {campo}."
        )

    return quantidade


def validar_consumo_custo(
    consumo: ConsumoTokens,
) -> None:

    if not isinstance(
        consumo,
        ConsumoTokens,
    ):

        raise ErroCustosIA(
            "Metadados de consumo inválidos."
        )

    campos = (
        "tokens_entrada",
        "tokens_saida",
        "tokens_total",
        "tokens_pensamento",
        "tokens_cache",
    )

    for campo in campos:

        validar_tokens_custo(
            getattr(consumo, campo),
            campo,
        )


def calcular_custo_tokens(
    quantidade: int | None,
    preco_por_milhao: Decimal | None,
) -> Decimal | None:
    """
    Calcula o custo de uma categoria de tokens.

    Zero tokens não gera custo.

    Uma quantidade desconhecida não pode ser
    tratada automaticamente como zero.
    """

    quantidade = validar_tokens_custo(
        quantidade,
        "tokens",
    )

    if preco_por_milhao is not None:

        if (
            not isinstance(
                preco_por_milhao,
                Decimal,
            )
            or not preco_por_milhao.is_finite()
            or preco_por_milhao < ZERO
        ):

            raise ErroCustosIA(
                "Preço por milhão inválido."
            )

    if quantidade == 0:

        return ZERO

    if preco_por_milhao == ZERO:

        return ZERO

    if (
        quantidade is None
        or preco_por_milhao is None
    ):

        return None

    with localcontext() as contexto:

        contexto.prec = max(
            50,
            len(str(quantidade))
            + len(
                preco_por_milhao
                .as_tuple()
                .digits
            )
            + 10,
        )

        return (
            Decimal(quantidade)
            * preco_por_milhao
            / TOKENS_POR_UNIDADE
        )


def calcular_tokens_entrada_sem_cache(
    consumo: ConsumoTokens,
    tarifa: TarifaModeloIA,
) -> int | None:
    """
    Identifica os tokens de entrada que devem
    receber a tarifa normal, sem duplicar cache.
    """

    entrada = consumo.tokens_entrada

    cache = consumo.tokens_cache

    if not tarifa.cache_incluido_na_entrada:

        return entrada

    if (
        entrada is not None
        and cache is not None
        and cache > entrada
    ):

        raise ErroCustosIA(
            "Os tokens de cache não podem superar "
            "os tokens de entrada quando já estão "
            "incluídos nessa categoria."
        )

    if entrada is None:

        return None

    if entrada == 0:

        return 0

    if cache is None:

        return None

    return entrada - cache


def calcular_custo_com_tarifa(
    *,
    consumo: ConsumoTokens,
    tarifa: TarifaModeloIA,
    data_referencia: date,
) -> CustoChamadaIA:
    """
    Calcula o custo estimado utilizando uma
    tarifa válida na data de referência.

    Não presume que metadados ausentes sejam zero.

    Não calcula armazenamento de cache,
    impostos ou outros serviços externos.
    """

    validar_consumo_custo(
        consumo
    )

    if not isinstance(
        tarifa,
        TarifaModeloIA,
    ):

        raise ErroCustosIA(
            "Tarifa de IA inválida."
        )

    if not tarifa.vigente_em(
        data_referencia
    ):

        raise ErroCustosIA(
            "A tarifa não está vigente "
            "na data de referência."
        )

    motivos = []

    entrada_sem_cache = (
        calcular_tokens_entrada_sem_cache(
            consumo,
            tarifa,
        )
    )

    custo_entrada = calcular_custo_tokens(
        entrada_sem_cache,
        tarifa.preco_entrada,
    )

    custo_saida = calcular_custo_tokens(
        consumo.tokens_saida,
        tarifa.preco_saida,
    )

    if tarifa.pensamento_incluido_na_saida:

        if (
            consumo.tokens_pensamento is not None
            and consumo.tokens_saida is not None
            and consumo.tokens_pensamento
            > consumo.tokens_saida
        ):

            raise ErroCustosIA(
                "Os tokens de pensamento não podem "
                "superar os tokens de saída quando "
                "já estão incluídos nessa categoria."
            )

        custo_pensamento = ZERO

    else:

        custo_pensamento = calcular_custo_tokens(
            consumo.tokens_pensamento,
            tarifa.preco_pensamento,
        )

    tokens_cache = consumo.tokens_cache

    if (
        tokens_cache is None
        and tarifa.cache_incluido_na_entrada
        and consumo.tokens_entrada == 0
    ):

        tokens_cache = 0

    custo_cache = calcular_custo_tokens(
        tokens_cache,
        tarifa.preco_cache,
    )

    componentes = {
        "entrada": custo_entrada,
        "saida": custo_saida,
        "pensamento": custo_pensamento,
        "cache": custo_cache,
    }

    for categoria, valor in componentes.items():

        if valor is None:

            motivos.append(
                f"custo_{categoria}_indeterminado"
            )

    custo_total = None

    if not motivos:

        with localcontext() as contexto:

            valores = tuple(
                componentes.values()
            )

            maior_posicao = max(
                valor.adjusted()
                for valor in valores
            )

            menor_expoente = min(
                valor.as_tuple().exponent
                for valor in valores
            )

            contexto.prec = max(
                50,
                maior_posicao
                - menor_expoente
                + 10,
            )

            custo_total = sum(
                valores,
                ZERO,
            )

    return CustoChamadaIA(

        provedor=tarifa.provedor,

        modelo=tarifa.modelo,

        data_referencia=data_referencia,

        tarifa=tarifa,

        custo_entrada=custo_entrada,

        custo_saida=custo_saida,

        custo_pensamento=custo_pensamento,

        custo_cache=custo_cache,

        custo_total_usd=custo_total,

        motivos=tuple(motivos),
    )


def calcular_custo_chamada(
    *,
    chamada: RegistroChamadaIA,
    data_referencia: date,
    modalidade: str = "standard",
    plano: str = "pago",
    tarifas=None,
) -> CustoChamadaIA:
    """
    Localiza a tarifa correspondente ao modelo
    e calcula o custo da chamada.

    Uma chamada com erro não é automaticamente
    considerada gratuita.

    Sem uma tarifa ou metadados suficientes,
    o custo permanece indeterminado.
    """

    if not isinstance(
        chamada,
        RegistroChamadaIA,
    ):

        raise ErroCustosIA(
            "Registro de chamada inválido."
        )

    validar_consumo_custo(
        chamada.consumo
    )

    tarifa = localizar_tarifa(

        provedor=chamada.provedor,

        modelo=chamada.modelo,

        data_referencia=data_referencia,

        modalidade=modalidade,

        plano=plano,

        tarifas=tarifas,
    )

    if tarifa is None:

        return CustoChamadaIA(

            provedor=chamada.provedor,

            modelo=chamada.modelo,

            data_referencia=data_referencia,

            motivos=(
                "tarifa_nao_encontrada",
            ),
        )

    return calcular_custo_com_tarifa(

        consumo=chamada.consumo,

        tarifa=tarifa,

        data_referencia=data_referencia,
    )


def valor_monetario_para_string(
    valor: Decimal | None,
) -> str | None:

    if valor is None:

        return None

    return format(
        valor,
        "f",
    )


def custo_chamada_para_dicionario(
    custo: CustoChamadaIA,
) -> dict:
    """
    Prepara os dados financeiros para
    serialização e apresentação futura.

    Mantém os valores monetários como strings
    para preservar a precisão decimal.
    """

    return {

        "provedor": custo.provedor,

        "modelo": custo.modelo,

        "data_referencia": (
            custo.data_referencia.isoformat()
        ),

        "moeda": "USD",

        "possui_tarifa": (
            custo.possui_tarifa
        ),

        "custo_determinado": (
            custo.custo_determinado
        ),

        "situacao": custo.situacao,

        "custo_entrada": (
            valor_monetario_para_string(
                custo.custo_entrada
            )
        ),

        "custo_saida": (
            valor_monetario_para_string(
                custo.custo_saida
            )
        ),

        "custo_pensamento": (
            valor_monetario_para_string(
                custo.custo_pensamento
            )
        ),

        "custo_cache": (
            valor_monetario_para_string(
                custo.custo_cache
            )
        ),

        "custo_total_usd": (
            valor_monetario_para_string(
                custo.custo_total_usd
            )
        ),

        "motivos": list(
            custo.motivos
        ),

        "tarifa_vigencia_inicio": (
            custo.tarifa.vigencia_inicio.isoformat()
            if custo.tarifa is not None
            else None
        ),

        "tarifa_modalidade": (
            custo.tarifa.modalidade
            if custo.tarifa is not None
            else None
        ),

        "tarifa_plano": (
            custo.tarifa.plano
            if custo.tarifa is not None
            else None
        ),
    }