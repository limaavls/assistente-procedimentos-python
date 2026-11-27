from dataclasses import dataclass
from datetime import date
from decimal import (
    Decimal,
    ROUND_HALF_UP,
    localcontext,
)

from tarifas_ia import (
    normalizar_valor_monetario,
    validar_data_tarifa,
    validar_texto_tarifa,
)

from custos_ia import (
    CustoChamadaIA,
    valor_monetario_para_string,
)

from metricas_custos_ia import (
    MetricasCustosIA,
)


ZERO = Decimal("0")

CENTAVOS = Decimal("0.01")


class ErroConversaoMonetariaIA(ValueError):
    """Erro controlado da conversão monetária."""


@dataclass(frozen=True)
class CotacaoCambial:
    """
    Cotação de referência para converter
    dólares americanos em reais.

    A cotação representa quantos reais
    equivalem a um dólar americano.
    """

    valor: Decimal

    data_referencia: date

    fonte: str = "informacao_manual"

    moeda_origem: str = "USD"

    moeda_destino: str = "BRL"

    def __post_init__(self):

        valor = normalizar_valor_monetario(
            self.valor
        )

        if valor <= ZERO:

            raise ErroConversaoMonetariaIA(
                "A cotação cambial deve ser "
                "superior a zero."
            )

        object.__setattr__(
            self,
            "valor",
            valor,
        )

        validar_data_tarifa(
            self.data_referencia,
            "referência cambial",
        )

        fonte = validar_texto_tarifa(
            self.fonte,
            "fonte cambial",
            500,
        )

        object.__setattr__(
            self,
            "fonte",
            fonte,
        )

        origem = validar_texto_tarifa(
            self.moeda_origem,
            "moeda de origem",
            10,
        ).upper()

        destino = validar_texto_tarifa(
            self.moeda_destino,
            "moeda de destino",
            10,
        ).upper()

        if origem != "USD" or destino != "BRL":

            raise ErroConversaoMonetariaIA(
                "A conversão deve utilizar "
                "USD como origem e BRL "
                "como destino."
            )

        object.__setattr__(
            self,
            "moeda_origem",
            origem,
        )

        object.__setattr__(
            self,
            "moeda_destino",
            destino,
        )


def validar_cotacao(
    cotacao: CotacaoCambial,
) -> CotacaoCambial:

    if not isinstance(
        cotacao,
        CotacaoCambial,
    ):

        raise ErroConversaoMonetariaIA(
            "Cotação cambial inválida."
        )

    return cotacao


def converter_usd_para_brl(
    valor_usd: Decimal | None,
    cotacao: CotacaoCambial,
) -> Decimal | None:
    """
    Converte USD para BRL sem arredondamento
    prematuro para centavos.

    Valores desconhecidos permanecem None.
    """

    cotacao = validar_cotacao(
        cotacao
    )

    if valor_usd is None:

        return None

    valor_usd = normalizar_valor_monetario(
        valor_usd
    )

    with localcontext() as contexto:

        contexto.prec = max(
            50,
            len(
                valor_usd.as_tuple().digits
            )
            + len(
                cotacao.valor.as_tuple().digits
            )
            + 10,
        )

        return (
            valor_usd
            * cotacao.valor
        )


def arredondar_para_centavos(
    valor: Decimal | None,
) -> Decimal | None:
    """
    Arredonda um valor para duas casas
    decimais exclusivamente para apresentação.
    """

    if valor is None:

        return None

    valor = normalizar_valor_monetario(
        valor
    )

    with localcontext() as contexto:

        contexto.prec = max(
            50,
            valor.adjusted() + 10,
            len(
                valor.as_tuple().digits
            ) + 10,
        )

        return valor.quantize(
            CENTAVOS,
            rounding=ROUND_HALF_UP,
        )


def formatar_valor_brl(
    valor: Decimal | None,
    *,
    casas_decimais: int = 2,
) -> str:
    """
    Formata valores monetários no padrão
    brasileiro.

    Permite mais casas decimais para
    apresentar custos muito pequenos.
    """

    if (
        isinstance(casas_decimais, bool)
        or not isinstance(casas_decimais, int)
        or not 0 <= casas_decimais <= 12
    ):

        raise ErroConversaoMonetariaIA(
            "Quantidade de casas decimais inválida."
        )

    if valor is None:

        return "Indeterminado"

    valor = normalizar_valor_monetario(
        valor
    )

    unidade = Decimal("1").scaleb(
        -casas_decimais
    )

    with localcontext() as contexto:

        contexto.prec = max(
            50,
            valor.adjusted()
            + casas_decimais
            + 10,
            len(
                valor.as_tuple().digits
            ) + 10,
        )

        valor = valor.quantize(
            unidade,
            rounding=ROUND_HALF_UP,
        )

    texto = format(
        valor,
        f",.{casas_decimais}f",
    )

    texto = (
        texto.replace(",", "#")
        .replace(".", ",")
        .replace("#", ".")
    )

    return f"R$ {texto}"


@dataclass(frozen=True)
class CustoChamadaConvertido:
    """
    Conversão monetária de uma chamada
    individual à inteligência artificial.
    """

    custo_original: CustoChamadaIA

    cotacao: CotacaoCambial

    custo_entrada_brl: Decimal | None

    custo_saida_brl: Decimal | None

    custo_pensamento_brl: Decimal | None

    custo_cache_brl: Decimal | None

    custo_total_brl: Decimal | None

    @property
    def custo_determinado(self) -> bool:

        return self.custo_total_brl is not None

    @property
    def custo_total_brl_centavos(
        self,
    ) -> Decimal | None:

        return arredondar_para_centavos(
            self.custo_total_brl
        )


@dataclass(frozen=True)
class MetricasCustosConvertidas:
    """
    Conversão dos indicadores financeiros
    consolidados de uma empresa.
    """

    metricas_originais: MetricasCustosIA

    cotacao: CotacaoCambial

    custo_entrada_brl: Decimal

    custo_saida_brl: Decimal

    custo_pensamento_brl: Decimal

    custo_cache_brl: Decimal

    custo_conhecido_brl: Decimal

    custo_total_brl: Decimal | None

    custo_medio_por_chamada_brl: Decimal | None

    @property
    def cobertura_financeira(self) -> float:

        return (
            self.metricas_originais
            .cobertura_financeira
        )

    @property
    def situacao(self) -> str:

        return (
            self.metricas_originais
            .situacao
        )

    @property
    def custo_completo(self) -> bool:

        return (
            self.metricas_originais
            .custo_completo
        )

    @property
    def custo_conhecido_brl_centavos(
        self,
    ) -> Decimal:

        return arredondar_para_centavos(
            self.custo_conhecido_brl
        )

    @property
    def custo_total_brl_centavos(
        self,
    ) -> Decimal | None:

        return arredondar_para_centavos(
            self.custo_total_brl
        )


def converter_custo_chamada(
    *,
    custo: CustoChamadaIA,
    cotacao: CotacaoCambial,
) -> CustoChamadaConvertido:
    """
    Converte os custos individuais de USD
    para BRL.

    Preserva a ausência de informações.
    """

    if not isinstance(
        custo,
        CustoChamadaIA,
    ):

        raise ErroConversaoMonetariaIA(
            "Custo de chamada inválido."
        )

    cotacao = validar_cotacao(
        cotacao
    )

    return CustoChamadaConvertido(

        custo_original=custo,

        cotacao=cotacao,

        custo_entrada_brl=(
            converter_usd_para_brl(
                custo.custo_entrada,
                cotacao,
            )
        ),

        custo_saida_brl=(
            converter_usd_para_brl(
                custo.custo_saida,
                cotacao,
            )
        ),

        custo_pensamento_brl=(
            converter_usd_para_brl(
                custo.custo_pensamento,
                cotacao,
            )
        ),

        custo_cache_brl=(
            converter_usd_para_brl(
                custo.custo_cache,
                cotacao,
            )
        ),

        custo_total_brl=(
            converter_usd_para_brl(
                custo.custo_total_usd,
                cotacao,
            )
        ),
    )


def converter_metricas_custos(
    *,
    metricas: MetricasCustosIA,
    cotacao: CotacaoCambial,
) -> MetricasCustosConvertidas:
    """
    Converte indicadores financeiros
    consolidados para reais.

    A mesma cotação é utilizada para
    todo o conjunto de indicadores.

    Isso representa uma conversão de
    referência, não necessariamente
    o câmbio efetivo do faturamento.
    """

    if not isinstance(
        metricas,
        MetricasCustosIA,
    ):

        raise ErroConversaoMonetariaIA(
            "Métricas financeiras inválidas."
        )

    cotacao = validar_cotacao(
        cotacao
    )

    return MetricasCustosConvertidas(

        metricas_originais=metricas,

        cotacao=cotacao,

        custo_entrada_brl=(
            converter_usd_para_brl(
                metricas.custo_entrada_usd,
                cotacao,
            )
        ),

        custo_saida_brl=(
            converter_usd_para_brl(
                metricas.custo_saida_usd,
                cotacao,
            )
        ),

        custo_pensamento_brl=(
            converter_usd_para_brl(
                metricas.custo_pensamento_usd,
                cotacao,
            )
        ),

        custo_cache_brl=(
            converter_usd_para_brl(
                metricas.custo_cache_usd,
                cotacao,
            )
        ),

        custo_conhecido_brl=(
            converter_usd_para_brl(
                metricas.custo_conhecido_usd,
                cotacao,
            )
        ),

        custo_total_brl=(
            converter_usd_para_brl(
                metricas.custo_total_usd,
                cotacao,
            )
        ),

        custo_medio_por_chamada_brl=(
            converter_usd_para_brl(
                metricas.custo_medio_por_chamada,
                cotacao,
            )
        ),
    )


def cotacao_para_dicionario(
    cotacao: CotacaoCambial,
) -> dict:

    return {

        "valor": (
            valor_monetario_para_string(
                cotacao.valor
            )
        ),

        "data_referencia": (
            cotacao.data_referencia.isoformat()
        ),

        "fonte": cotacao.fonte,

        "moeda_origem": cotacao.moeda_origem,

        "moeda_destino": cotacao.moeda_destino,
    }


def custo_convertido_para_dicionario(
    custo: CustoChamadaConvertido,
) -> dict:

    return {

        "provedor": (
            custo.custo_original.provedor
        ),

        "modelo": (
            custo.custo_original.modelo
        ),

        "data_referencia_tarifa": (
            custo.custo_original
            .data_referencia.isoformat()
        ),

        "moeda": "BRL",

        "situacao": (
            custo.custo_original.situacao
        ),

        "custo_determinado": (
            custo.custo_determinado
        ),

        "custo_total_usd": (
            valor_monetario_para_string(
                custo.custo_original.custo_total_usd
            )
        ),

        "custo_entrada_brl": (
            valor_monetario_para_string(
                custo.custo_entrada_brl
            )
        ),

        "custo_saida_brl": (
            valor_monetario_para_string(
                custo.custo_saida_brl
            )
        ),

        "custo_pensamento_brl": (
            valor_monetario_para_string(
                custo.custo_pensamento_brl
            )
        ),

        "custo_cache_brl": (
            valor_monetario_para_string(
                custo.custo_cache_brl
            )
        ),

        "custo_total_brl": (
            valor_monetario_para_string(
                custo.custo_total_brl
            )
        ),

        "custo_total_formatado": (
            formatar_valor_brl(
                custo.custo_total_brl,
                casas_decimais=8,
            )
        ),

        "motivos": list(
            custo.custo_original.motivos
        ),

        "cotacao": cotacao_para_dicionario(
            custo.cotacao
        ),
    }


def metricas_convertidas_para_dicionario(
    metricas: MetricasCustosConvertidas,
) -> dict:

    originais = metricas.metricas_originais

    return {

        "empresa_id": originais.empresa_id,

        "usuario_id": originais.usuario_id,

        "provedor": originais.provedor,

        "modelo": originais.modelo,

        "modalidade": originais.modalidade,

        "plano": originais.plano,

        "moeda": "BRL",

        "total_chamadas": (
            originais.total_chamadas
        ),

        "chamadas_custo_determinado": (
            originais.chamadas_custo_determinado
        ),

        "chamadas_custo_indeterminado": (
            originais.chamadas_custo_indeterminado
        ),

        "cobertura_financeira": (
            metricas.cobertura_financeira
        ),

        "custo_completo": (
            metricas.custo_completo
        ),

        "situacao": metricas.situacao,

        "custo_conhecido_usd": (
            valor_monetario_para_string(
                originais.custo_conhecido_usd
            )
        ),

        "custo_total_usd": (
            valor_monetario_para_string(
                originais.custo_total_usd
            )
        ),

        "custo_entrada_brl": (
            valor_monetario_para_string(
                metricas.custo_entrada_brl
            )
        ),

        "custo_saida_brl": (
            valor_monetario_para_string(
                metricas.custo_saida_brl
            )
        ),

        "custo_pensamento_brl": (
            valor_monetario_para_string(
                metricas.custo_pensamento_brl
            )
        ),

        "custo_cache_brl": (
            valor_monetario_para_string(
                metricas.custo_cache_brl
            )
        ),

        "custo_conhecido_brl": (
            valor_monetario_para_string(
                metricas.custo_conhecido_brl
            )
        ),

        "custo_total_brl": (
            valor_monetario_para_string(
                metricas.custo_total_brl
            )
        ),

        "custo_medio_por_chamada_brl": (
            valor_monetario_para_string(
                metricas.custo_medio_por_chamada_brl
            )
        ),

        "custo_conhecido_formatado": (
            formatar_valor_brl(
                metricas.custo_conhecido_brl
            )
        ),

        "custo_total_formatado": (
            formatar_valor_brl(
                metricas.custo_total_brl
            )
        ),

        "custo_medio_formatado": (
            formatar_valor_brl(
                metricas.custo_medio_por_chamada_brl,
                casas_decimais=8,
            )
        ),

        "simulacao_tarifaria": (
            originais.data_referencia_tarifas
            is not None
        ),

        "data_referencia_tarifas": (
            originais.data_referencia_tarifas.isoformat()
            if originais.data_referencia_tarifas
            is not None
            else None
        ),

        "motivos_indeterminacao": dict(
            originais.motivos_indeterminacao
        ),

        "cotacao": cotacao_para_dicionario(
            metricas.cotacao
        ),
    }