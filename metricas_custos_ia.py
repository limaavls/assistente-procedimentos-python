from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, localcontext
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from modelos import RegistroUtilizacaoIA

from monitoramento_ia import (
    ConsumoTokens,
    RegistroChamadaIA,
)

from custos_ia import (
    ErroCustosIA,
    calcular_custo_chamada,
    valor_monetario_para_string,
)

from tarifas_ia import (
    TARIFAS_PADRAO,
    validar_catalogo_tarifas,
    validar_data_tarifa,
    validar_texto_tarifa,
)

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


ZERO = Decimal("0")

TAMANHO_LOTE = 500


class ErroMetricasCustosIA(ValueError):
    """Erro controlado das métricas financeiras."""


def somar_valores_monetarios(
    primeiro: Decimal,
    segundo: Decimal,
) -> Decimal:
    """
    Soma valores monetários preservando
    a precisão decimal.
    """

    with localcontext() as contexto:

        maior_posicao = max(
            primeiro.adjusted(),
            segundo.adjusted(),
        )

        menor_expoente = min(
            primeiro.as_tuple().exponent,
            segundo.as_tuple().exponent,
        )

        contexto.prec = max(
            50,
            maior_posicao
            - menor_expoente
            + 10,
        )

        return primeiro + segundo


def dividir_valor_monetario(
    valor: Decimal,
    quantidade: int,
) -> Decimal | None:

    if quantidade <= 0:
        return None

    with localcontext() as contexto:

        contexto.prec = max(
            50,
            len(
                valor.as_tuple().digits
            ) + 10,
        )

        return (
            valor
            / Decimal(quantidade)
        )


@dataclass(frozen=True)
class MetricasCustosIA:
    """
    Indicadores financeiros consolidados.

    Os valores representam estimativas
    em dólares americanos.

    O custo conhecido considera apenas
    chamadas cujo custo foi determinado.

    Não representa necessariamente
    o faturamento efetivo do provedor.
    """

    empresa_id: str

    usuario_id: str | None = None

    provedor: str | None = None

    modelo: str | None = None

    modalidade: str = "standard"

    plano: str = "pago"

    total_chamadas: int = 0

    chamadas_sucesso: int = 0

    chamadas_erro: int = 0

    chamadas_com_tarifa: int = 0

    chamadas_sem_tarifa: int = 0

    chamadas_custo_determinado: int = 0

    chamadas_custo_indeterminado: int = 0

    chamadas_dados_invalidos: int = 0

    custo_entrada_usd: Decimal = ZERO

    custo_saida_usd: Decimal = ZERO

    custo_pensamento_usd: Decimal = ZERO

    custo_cache_usd: Decimal = ZERO

    custo_conhecido_usd: Decimal = ZERO

    motivos_indeterminacao: tuple[
        tuple[str, int], ...
    ] = ()

    periodo: PeriodoMetricas | None = None

    data_referencia_tarifas: date | None = None

    @property
    def cobertura_financeira(self) -> float:

        return calcular_percentual(
            self.chamadas_custo_determinado,
            self.total_chamadas,
        )

    @property
    def cobertura_tarifas(self) -> float:

        return calcular_percentual(
            self.chamadas_com_tarifa,
            self.total_chamadas,
        )

    @property
    def custo_completo(self) -> bool:

        return (
            self.total_chamadas > 0
            and self.chamadas_custo_indeterminado == 0
        )

    @property
    def custo_total_usd(self) -> Decimal | None:

        if self.total_chamadas == 0:

            return ZERO

        if not self.custo_completo:

            return None

        return self.custo_conhecido_usd

    @property
    def custo_medio_por_chamada(
        self,
    ) -> Decimal | None:

        return dividir_valor_monetario(
            self.custo_conhecido_usd,
            self.chamadas_custo_determinado,
        )

    @property
    def situacao(self) -> str:

        if self.total_chamadas == 0:

            return "sem_chamadas"

        if self.chamadas_custo_determinado == 0:

            return "indeterminado"

        if self.custo_completo:

            return "completo"

        return "parcial"


@dataclass
class AcumuladorCustosIA:
    """Estrutura interna de acumulação financeira."""

    total_chamadas: int = 0

    chamadas_sucesso: int = 0

    chamadas_erro: int = 0

    chamadas_com_tarifa: int = 0

    chamadas_sem_tarifa: int = 0

    chamadas_custo_determinado: int = 0

    chamadas_custo_indeterminado: int = 0

    chamadas_dados_invalidos: int = 0

    custo_entrada_usd: Decimal = ZERO

    custo_saida_usd: Decimal = ZERO

    custo_pensamento_usd: Decimal = ZERO

    custo_cache_usd: Decimal = ZERO

    custo_conhecido_usd: Decimal = ZERO

    motivos: Counter = field(
        default_factory=Counter
    )


def obter_data_registro_utc(
    criado_em: datetime,
) -> date:
    """
    Obtém a data UTC de referência da chamada.

    Datas sem timezone provenientes do SQLite
    são interpretadas como UTC, conforme
    a convenção utilizada pelo projeto.
    """

    if not isinstance(
        criado_em,
        datetime,
    ):

        raise ErroMetricasCustosIA(
            "Data do registro inválida."
        )

    if criado_em.tzinfo is None:

        criado_em = criado_em.replace(
            tzinfo=timezone.utc
        )

    return criado_em.astimezone(
        timezone.utc
    ).date()


def converter_registro_em_chamada(
    registro: RegistroUtilizacaoIA,
) -> RegistroChamadaIA:
    """
    Converte um registro persistido
    para o formato do motor financeiro.
    """

    return RegistroChamadaIA(

        provedor=registro.provedor,

        modelo=registro.modelo,

        sucesso=registro.sucesso,

        duracao_ms=registro.duracao_ms,

        consumo=ConsumoTokens(

            tokens_entrada=(
                registro.tokens_entrada
            ),

            tokens_saida=(
                registro.tokens_saida
            ),

            tokens_total=(
                registro.tokens_total
            ),

            tokens_pensamento=(
                registro.tokens_pensamento
            ),

            tokens_cache=(
                registro.tokens_cache
            ),
        ),

        tipo_erro=registro.tipo_erro,

        codigo_erro=registro.codigo_erro,
    )


def acumular_custo_registro(
    acumulador: AcumuladorCustosIA,
    *,
    registro: RegistroUtilizacaoIA,
    modalidade: str,
    plano: str,
    tarifas,
    data_referencia_tarifas: date | None,
) -> None:

    acumulador.total_chamadas += 1

    if registro.sucesso:

        acumulador.chamadas_sucesso += 1

    else:

        acumulador.chamadas_erro += 1

    data_referencia = (
        data_referencia_tarifas
        if data_referencia_tarifas is not None
        else obter_data_registro_utc(
            registro.criado_em_utc
        )
    )

    chamada = converter_registro_em_chamada(
        registro
    )

    try:

        custo = calcular_custo_chamada(

            chamada=chamada,

            data_referencia=data_referencia,

            modalidade=modalidade,

            plano=plano,

            tarifas=tarifas,
        )

    except ErroCustosIA:

        acumulador.chamadas_dados_invalidos += 1

        acumulador.chamadas_custo_indeterminado += 1

        acumulador.motivos[
            "dados_consumo_invalidos"
        ] += 1

        return

    if custo.possui_tarifa:

        acumulador.chamadas_com_tarifa += 1

    else:

        acumulador.chamadas_sem_tarifa += 1

    if not custo.custo_determinado:

        acumulador.chamadas_custo_indeterminado += 1

        acumulador.motivos.update(
            custo.motivos
        )

        return

    acumulador.chamadas_custo_determinado += 1

    componentes = (

        (
            "custo_entrada_usd",
            custo.custo_entrada,
        ),

        (
            "custo_saida_usd",
            custo.custo_saida,
        ),

        (
            "custo_pensamento_usd",
            custo.custo_pensamento,
        ),

        (
            "custo_cache_usd",
            custo.custo_cache,
        ),

        (
            "custo_conhecido_usd",
            custo.custo_total_usd,
        ),
    )

    for campo, valor in componentes:

        if valor is not None:

            setattr(

                acumulador,

                campo,

                somar_valores_monetarios(
                    getattr(
                        acumulador,
                        campo,
                    ),
                    valor,
                ),
            )


def gerar_metricas_custos_ia(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None = None,
    provedor: str | None = None,
    modelo: str | None = None,
    periodo: PeriodoMetricas | None = None,
    modalidade: str = "standard",
    plano: str = "pago",
    tarifas=None,
    data_referencia_tarifas: date | None = None,
) -> MetricasCustosIA:
    """
    Consolida os custos financeiros das
    chamadas registradas no banco.

    Por padrão, utiliza a tarifa vigente
    na data UTC de cada registro.

    Uma data de referência explícita permite
    simular os custos históricos com outra
    tabela de preços.

    Os registros são processados em lotes,
    sem aplicar o limite da listagem comum.

    A autorização administrativa deve ser
    validada antes da chamada.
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

    catalogo = validar_catalogo_tarifas(

        TARIFAS_PADRAO

        if tarifas is None

        else tarifas
    )

    if data_referencia_tarifas is not None:

        validar_data_tarifa(
            data_referencia_tarifas,
            "referência das tarifas",
        )

    registro = RegistroUtilizacaoIA

    consulta = select(
        registro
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

    consulta = consulta.order_by(

        registro.criado_em_utc.asc(),

        registro.id.asc(),

    ).execution_options(

        yield_per=TAMANHO_LOTE
    )

    acumulador = AcumuladorCustosIA()

    registros = sessao.scalars(
        consulta
    )

    try:

        for item in registros:

            acumular_custo_registro(

                acumulador,

                registro=item,

                modalidade=modalidade,

                plano=plano,

                tarifas=catalogo,

                data_referencia_tarifas=(
                    data_referencia_tarifas
                ),
            )

    finally:

        registros.close()

    return MetricasCustosIA(

        empresa_id=empresa.id,

        usuario_id=(
            usuario.id
            if usuario is not None
            else None
        ),

        provedor=provedor,

        modelo=modelo,

        modalidade=modalidade,

        plano=plano,

        total_chamadas=(
            acumulador.total_chamadas
        ),

        chamadas_sucesso=(
            acumulador.chamadas_sucesso
        ),

        chamadas_erro=(
            acumulador.chamadas_erro
        ),

        chamadas_com_tarifa=(
            acumulador.chamadas_com_tarifa
        ),

        chamadas_sem_tarifa=(
            acumulador.chamadas_sem_tarifa
        ),

        chamadas_custo_determinado=(
            acumulador.chamadas_custo_determinado
        ),

        chamadas_custo_indeterminado=(
            acumulador.chamadas_custo_indeterminado
        ),

        chamadas_dados_invalidos=(
            acumulador.chamadas_dados_invalidos
        ),

        custo_entrada_usd=(
            acumulador.custo_entrada_usd
        ),

        custo_saida_usd=(
            acumulador.custo_saida_usd
        ),

        custo_pensamento_usd=(
            acumulador.custo_pensamento_usd
        ),

        custo_cache_usd=(
            acumulador.custo_cache_usd
        ),

        custo_conhecido_usd=(
            acumulador.custo_conhecido_usd
        ),

        motivos_indeterminacao=tuple(
            sorted(
                acumulador.motivos.items()
            )
        ),

        periodo=periodo,

        data_referencia_tarifas=(
            data_referencia_tarifas
        ),
    )


def metricas_custos_para_dicionario(
    metricas: MetricasCustosIA,
) -> dict:
    """
    Converte os indicadores financeiros
    para apresentação e serialização.

    Os valores monetários são mantidos
    como strings.
    """

    return {

        "empresa_id": metricas.empresa_id,

        "usuario_id": metricas.usuario_id,

        "provedor": metricas.provedor,

        "modelo": metricas.modelo,

        "modalidade": metricas.modalidade,

        "plano": metricas.plano,

        "moeda": "USD",

        "total_chamadas": (
            metricas.total_chamadas
        ),

        "chamadas_sucesso": (
            metricas.chamadas_sucesso
        ),

        "chamadas_erro": (
            metricas.chamadas_erro
        ),

        "chamadas_com_tarifa": (
            metricas.chamadas_com_tarifa
        ),

        "chamadas_sem_tarifa": (
            metricas.chamadas_sem_tarifa
        ),

        "chamadas_custo_determinado": (
            metricas.chamadas_custo_determinado
        ),

        "chamadas_custo_indeterminado": (
            metricas.chamadas_custo_indeterminado
        ),

        "chamadas_dados_invalidos": (
            metricas.chamadas_dados_invalidos
        ),

        "cobertura_financeira": (
            metricas.cobertura_financeira
        ),

        "cobertura_tarifas": (
            metricas.cobertura_tarifas
        ),

        "custo_completo": (
            metricas.custo_completo
        ),

        "situacao": metricas.situacao,

        "custo_entrada_usd": (
            valor_monetario_para_string(
                metricas.custo_entrada_usd
            )
        ),

        "custo_saida_usd": (
            valor_monetario_para_string(
                metricas.custo_saida_usd
            )
        ),

        "custo_pensamento_usd": (
            valor_monetario_para_string(
                metricas.custo_pensamento_usd
            )
        ),

        "custo_cache_usd": (
            valor_monetario_para_string(
                metricas.custo_cache_usd
            )
        ),

        "custo_conhecido_usd": (
            valor_monetario_para_string(
                metricas.custo_conhecido_usd
            )
        ),

        "custo_total_usd": (
            valor_monetario_para_string(
                metricas.custo_total_usd
            )
        ),

        "custo_medio_por_chamada": (
            valor_monetario_para_string(
                metricas.custo_medio_por_chamada
            )
        ),

        "motivos_indeterminacao": dict(
            metricas.motivos_indeterminacao
        ),

        "simulacao_tarifaria": (
            metricas.data_referencia_tarifas
            is not None
        ),

        "data_referencia_tarifas": (

            metricas.data_referencia_tarifas.isoformat()

            if metricas.data_referencia_tarifas
            is not None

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