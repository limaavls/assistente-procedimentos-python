from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


class ErroTarifasIA(ValueError):
    """Erro controlado do cadastro de tarifas."""


MOEDA_PADRAO = "USD"

TOKENS_POR_UNIDADE = Decimal("1000000")

FONTE_OFICIAL_GEMINI = (
    "https://ai.google.dev/gemini-api/docs/pricing"
)


def validar_texto_tarifa(
    valor: str,
    campo: str,
    limite: int = 160,
) -> str:
    """Valida os campos textuais das tarifas."""

    if not isinstance(valor, str):

        raise ErroTarifasIA(
            f"O campo {campo} é inválido."
        )

    valor = valor.strip()

    if not valor or len(valor) > limite:

        raise ErroTarifasIA(
            f"O campo {campo} é inválido."
        )

    return valor


def normalizar_valor_monetario(
    valor,
) -> Decimal:
    """
    Converte valores monetários para Decimal.

    Não utiliza float para evitar imprecisões
    em cálculos financeiros.
    """

    if isinstance(valor, bool):

        raise ErroTarifasIA(
            "Valor monetário inválido."
        )

    if not isinstance(
        valor,
        (Decimal, str, int),
    ):

        raise ErroTarifasIA(
            "Valor monetário inválido. "
            "Utilize Decimal, string ou inteiro."
        )

    try:

        resultado = Decimal(valor)

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        raise ErroTarifasIA(
            "Valor monetário inválido."
        ) from None

    if (
        not resultado.is_finite()
        or resultado < 0
    ):

        raise ErroTarifasIA(
            "O valor monetário deve ser "
            "finito e não negativo."
        )

    return resultado


def validar_data_tarifa(
    valor: date,
    campo: str,
) -> date:

    if (
        not isinstance(valor, date)
        or isinstance(valor, datetime)
    ):

        raise ErroTarifasIA(
            f"A data de {campo} é inválida."
        )

    return valor


@dataclass(frozen=True)
class TarifaModeloIA:
    """
    Tarifa de referência para um modelo de IA.

    Todos os preços são expressos em dólares
    americanos por milhão de tokens.

    O intervalo de vigência possui início
    inclusivo e final exclusivo.

    A data inicial representa a data a partir
    da qual a aplicação utiliza esta referência,
    não necessariamente a data oficial em que
    o provedor começou a praticar o preço.
    """

    provedor: str

    modelo: str

    preco_entrada: Decimal

    preco_saida: Decimal

    preco_pensamento: Decimal

    preco_cache: Decimal | None

    vigencia_inicio: date

    data_verificacao: date

    fonte: str

    vigencia_fim: date | None = None

    moeda: str = MOEDA_PADRAO

    modalidade: str = "standard"

    plano: str = "pago"

    cache_incluido_na_entrada: bool = True

    pensamento_incluido_na_saida: bool = False

    def __post_init__(self):

        campos_textuais = (
            ("provedor", 40),
            ("modelo", 160),
            ("moeda", 10),
            ("modalidade", 40),
            ("plano", 40),
            ("fonte", 1000),
        )

        for campo, limite in campos_textuais:

            valor = validar_texto_tarifa(
                getattr(self, campo),
                campo,
                limite,
            )

            if campo in (
                "provedor",
                "modalidade",
                "plano",
            ):

                valor = valor.lower()

            if campo == "moeda":

                valor = valor.upper()

            object.__setattr__(
                self,
                campo,
                valor,
            )

        if self.moeda != MOEDA_PADRAO:

            raise ErroTarifasIA(
                "A tarifa deve utilizar USD."
            )

        campos_monetarios = (
            "preco_entrada",
            "preco_saida",
            "preco_pensamento",
        )

        for campo in campos_monetarios:

            valor = normalizar_valor_monetario(
                getattr(self, campo)
            )

            object.__setattr__(
                self,
                campo,
                valor,
            )

        if self.preco_cache is not None:

            object.__setattr__(
                self,
                "preco_cache",
                normalizar_valor_monetario(
                    self.preco_cache
                ),
            )

        validar_data_tarifa(
            self.vigencia_inicio,
            "início da vigência",
        )

        validar_data_tarifa(
            self.data_verificacao,
            "verificação",
        )

        if self.vigencia_fim is not None:

            validar_data_tarifa(
                self.vigencia_fim,
                "fim da vigência",
            )

            if (
                self.vigencia_fim
                <= self.vigencia_inicio
            ):

                raise ErroTarifasIA(
                    "O fim da vigência deve ser "
                    "posterior ao início."
                )

        for campo in (
            "cache_incluido_na_entrada",
            "pensamento_incluido_na_saida",
        ):

            if not isinstance(
                getattr(self, campo),
                bool,
            ):

                raise ErroTarifasIA(
                    f"O campo {campo} deve ser booleano."
                )

    def vigente_em(
        self,
        data_referencia: date,
    ) -> bool:

        validar_data_tarifa(
            data_referencia,
            "referência",
        )

        if data_referencia < self.vigencia_inicio:

            return False

        if (
            self.vigencia_fim is not None
            and data_referencia >= self.vigencia_fim
        ):

            return False

        return True

    @property
    def possui_tarifa_cache(self) -> bool:

        return self.preco_cache is not None


TARIFAS_PADRAO = (

    TarifaModeloIA(

        provedor="gemini",

        modelo="gemini-3.5-flash-lite",

        preco_entrada=Decimal("0.30"),

        preco_saida=Decimal("2.50"),

        preco_pensamento=Decimal("2.50"),

        preco_cache=Decimal("0.03"),

        vigencia_inicio=date(
            2026, 11, 27
        ),

        data_verificacao=date(
            2026, 11, 27
        ),

        fonte=FONTE_OFICIAL_GEMINI,

        modalidade="standard",

        plano="pago",

        cache_incluido_na_entrada=True,

        pensamento_incluido_na_saida=False,
    ),

)


def chave_tarifa(
    tarifa: TarifaModeloIA,
) -> tuple[str, str, str, str]:

    return (
        tarifa.provedor,
        tarifa.modelo,
        tarifa.modalidade,
        tarifa.plano,
    )


def tarifas_sobrepostas(
    primeira: TarifaModeloIA,
    segunda: TarifaModeloIA,
) -> bool:
    """
    Identifica tarifas incompatíveis que possuem
    intervalos de vigência sobrepostos.
    """

    if chave_tarifa(primeira) != chave_tarifa(segunda):

        return False

    inicio_antes_do_fim_segunda = (
        segunda.vigencia_fim is None
        or primeira.vigencia_inicio
        < segunda.vigencia_fim
    )

    inicio_antes_do_fim_primeira = (
        primeira.vigencia_fim is None
        or segunda.vigencia_inicio
        < primeira.vigencia_fim
    )

    return (
        inicio_antes_do_fim_segunda
        and inicio_antes_do_fim_primeira
    )


def validar_catalogo_tarifas(
    tarifas,
) -> tuple[TarifaModeloIA, ...]:
    """
    Valida um catálogo de tarifas.

    Não permite duas tarifas simultaneamente
    vigentes para a mesma combinação de
    provedor, modelo, modalidade e plano.
    """

    try:

        tarifas = tuple(tarifas)

    except TypeError:

        raise ErroTarifasIA(
            "Catálogo de tarifas inválido."
        ) from None

    for tarifa in tarifas:

        if not isinstance(
            tarifa,
            TarifaModeloIA,
        ):

            raise ErroTarifasIA(
                "O catálogo possui uma tarifa inválida."
            )

    for indice, primeira in enumerate(tarifas):

        for segunda in tarifas[indice + 1:]:

            if tarifas_sobrepostas(
                primeira,
                segunda,
            ):

                raise ErroTarifasIA(
                    "Existem tarifas com períodos "
                    "de vigência sobrepostos."
                )

    return tarifas


def localizar_tarifa(
    *,
    provedor: str,
    modelo: str,
    data_referencia: date,
    modalidade: str = "standard",
    plano: str = "pago",
    tarifas=None,
) -> TarifaModeloIA | None:
    """
    Localiza a tarifa vigente na data informada.

    Retorna None quando não existe uma tarifa
    cadastrada para a combinação solicitada.

    Nunca utiliza automaticamente preços
    de modelos diferentes.
    """

    provedor = validar_texto_tarifa(
        provedor,
        "provedor",
        40,
    ).lower()

    modelo = validar_texto_tarifa(
        modelo,
        "modelo",
        160,
    )

    modalidade = validar_texto_tarifa(
        modalidade,
        "modalidade",
        40,
    ).lower()

    plano = validar_texto_tarifa(
        plano,
        "plano",
        40,
    ).lower()

    validar_data_tarifa(
        data_referencia,
        "referência",
    )

    catalogo = validar_catalogo_tarifas(
        TARIFAS_PADRAO
        if tarifas is None
        else tarifas
    )

    for tarifa in catalogo:

        if (
            tarifa.provedor == provedor
            and tarifa.modelo == modelo
            and tarifa.modalidade == modalidade
            and tarifa.plano == plano
            and tarifa.vigente_em(
                data_referencia
            )
        ):

            return tarifa

    return None


def listar_tarifas(
    *,
    provedor: str | None = None,
    modelo: str | None = None,
    data_referencia: date | None = None,
    tarifas=None,
) -> tuple[TarifaModeloIA, ...]:
    """
    Lista as tarifas cadastradas.

    Permite filtrar por provedor, modelo
    e data de vigência.
    """

    catalogo = validar_catalogo_tarifas(
        TARIFAS_PADRAO
        if tarifas is None
        else tarifas
    )

    if provedor is not None:

        provedor = validar_texto_tarifa(
            provedor,
            "provedor",
            40,
        ).lower()

    if modelo is not None:

        modelo = validar_texto_tarifa(
            modelo,
            "modelo",
            160,
        )

    if data_referencia is not None:

        validar_data_tarifa(
            data_referencia,
            "referência",
        )

    resultado = []

    for tarifa in catalogo:

        if (
            provedor is not None
            and tarifa.provedor != provedor
        ):

            continue

        if (
            modelo is not None
            and tarifa.modelo != modelo
        ):

            continue

        if (
            data_referencia is not None
            and not tarifa.vigente_em(
                data_referencia
            )
        ):

            continue

        resultado.append(tarifa)

    return tuple(

        sorted(
            resultado,
            key=lambda item: (
                item.provedor,
                item.modelo,
                item.modalidade,
                item.plano,
                item.vigencia_inicio,
            ),
        )
    )


def tarifa_para_dicionario(
    tarifa: TarifaModeloIA,
) -> dict:
    """
    Converte a tarifa para apresentação.

    Os valores monetários são serializados
    como strings para preservar a precisão.
    """

    return {

        "provedor": tarifa.provedor,

        "modelo": tarifa.modelo,

        "moeda": tarifa.moeda,

        "modalidade": tarifa.modalidade,

        "plano": tarifa.plano,

        "preco_entrada": str(
            tarifa.preco_entrada
        ),

        "preco_saida": str(
            tarifa.preco_saida
        ),

        "preco_pensamento": str(
            tarifa.preco_pensamento
        ),

        "preco_cache": (
            str(tarifa.preco_cache)
            if tarifa.preco_cache is not None
            else None
        ),

        "tokens_por_unidade": int(
            TOKENS_POR_UNIDADE
        ),

        "cache_incluido_na_entrada": (
            tarifa.cache_incluido_na_entrada
        ),

        "pensamento_incluido_na_saida": (
            tarifa.pensamento_incluido_na_saida
        ),

        "possui_tarifa_cache": (
            tarifa.possui_tarifa_cache
        ),

        "vigencia_inicio": (
            tarifa.vigencia_inicio.isoformat()
        ),

        "vigencia_fim": (
            tarifa.vigencia_fim.isoformat()
            if tarifa.vigencia_fim is not None
            else None
        ),

        "data_verificacao": (
            tarifa.data_verificacao.isoformat()
        ),

        "fonte": tarifa.fonte,
    }


def tarifas_para_tabela(
    tarifas: tuple[TarifaModeloIA, ...],
) -> list[dict]:

    return [

        tarifa_para_dicionario(tarifa)

        for tarifa in tarifas
    ]