from dataclasses import dataclass
from math import isfinite
from time import perf_counter


class ErroMonitoramentoIA(ValueError):
    """Erro controlado do monitoramento da IA."""


@dataclass(frozen=True)
class ConsumoTokens:
    """Consumo informado pelo provedor de IA."""

    tokens_entrada: int | None = None
    tokens_saida: int | None = None
    tokens_total: int | None = None
    tokens_pensamento: int | None = None
    tokens_cache: int | None = None

    @property
    def possui_metadados(self) -> bool:
        return any(
            valor is not None
            for valor in (
                self.tokens_entrada,
                self.tokens_saida,
                self.tokens_total,
                self.tokens_pensamento,
                self.tokens_cache,
            )
        )


@dataclass(frozen=True)
class RegistroChamadaIA:
    """Informações operacionais de uma chamada à IA."""

    modelo: str
    sucesso: bool
    duracao_ms: float
    consumo: ConsumoTokens

    provedor: str = "gemini"
    tipo_erro: str | None = None
    codigo_erro: int | None = None

    @property
    def duracao_segundos(self) -> float:
        return round(
            self.duracao_ms / 1000,
            3,
        )


def normalizar_quantidade_tokens(
    valor,
) -> int | None:
    """
    Preserva a diferença entre zero tokens
    e ausência de informações do provedor.
    """

    if valor is None:
        return None

    if (
        isinstance(valor, bool)
        or not isinstance(valor, int)
        or valor < 0
    ):
        return None

    return valor


def extrair_campo(
    objeto,
    campo: str,
):
    """
    Obtém informações de objetos retornados
    pelo SDK ou de dicionários utilizados
    durante os testes.
    """

    if objeto is None:
        return None

    if isinstance(objeto, dict):
        return objeto.get(campo)

    return getattr(
        objeto,
        campo,
        None,
    )


def extrair_consumo_tokens(
    resposta,
) -> ConsumoTokens:
    """
    Extrai os metadados de utilização
    retornados pela Gemini.

    Nenhuma quantidade é inventada quando
    o provedor não disponibiliza o valor.
    """

    metadados = extrair_campo(
        resposta,
        "usage_metadata",
    )

    if metadados is None:
        return ConsumoTokens()

    return ConsumoTokens(

        tokens_entrada=(
            normalizar_quantidade_tokens(
                extrair_campo(
                    metadados,
                    "prompt_token_count",
                )
            )
        ),

        tokens_saida=(
            normalizar_quantidade_tokens(
                extrair_campo(
                    metadados,
                    "candidates_token_count",
                )
            )
        ),

        tokens_total=(
            normalizar_quantidade_tokens(
                extrair_campo(
                    metadados,
                    "total_token_count",
                )
            )
        ),

        tokens_pensamento=(
            normalizar_quantidade_tokens(
                extrair_campo(
                    metadados,
                    "thoughts_token_count",
                )
            )
        ),

        tokens_cache=(
            normalizar_quantidade_tokens(
                extrair_campo(
                    metadados,
                    "cached_content_token_count",
                )
            )
        ),
    )


def iniciar_cronometro() -> float:
    """
    Inicia uma medição monotônica,
    independente do relógio do computador.
    """

    return perf_counter()


def calcular_duracao_ms(
    inicio: float,
    *,
    fim: float | None = None,
) -> float:
    """Calcula o tempo decorrido em milissegundos."""

    if fim is None:
        fim = perf_counter()

    for valor in (inicio, fim):

        if (
            isinstance(valor, bool)
            or not isinstance(valor, (int, float))
            or not isfinite(valor)
        ):
            raise ErroMonitoramentoIA(
                "Tempo de monitoramento inválido."
            )

    if fim < inicio:
        raise ErroMonitoramentoIA(
            "O tempo final não pode ser "
            "anterior ao tempo inicial."
        )

    return round(
        (fim - inicio) * 1000,
        3,
    )


def validar_modelo_monitorado(
    modelo: str,
) -> str:

    if (
        not isinstance(modelo, str)
        or not modelo.strip()
    ):
        raise ErroMonitoramentoIA(
            "O modelo de IA é obrigatório."
        )

    return modelo.strip()


def normalizar_codigo_erro(
    codigo,
) -> int | None:

    if (
        isinstance(codigo, bool)
        or not isinstance(codigo, int)
        or not 100 <= codigo <= 599
    ):
        return None

    return codigo


def criar_registro_sucesso(
    *,
    modelo: str,
    resposta,
    inicio: float,
    fim: float | None = None,
) -> RegistroChamadaIA:
    """
    Registra uma chamada que recebeu retorno
    do provedor.

    O sucesso da API não significa que a
    resposta foi aprovada pela validação
    documental da aplicação.
    """

    modelo = validar_modelo_monitorado(
        modelo
    )

    consumo = extrair_consumo_tokens(
        resposta
    )

    duracao = calcular_duracao_ms(
        inicio,
        fim=fim,
    )

    return RegistroChamadaIA(
        modelo=modelo,
        sucesso=True,
        duracao_ms=duracao,
        consumo=consumo,
    )


def criar_registro_erro(
    *,
    modelo: str,
    erro: Exception,
    inicio: float,
    fim: float | None = None,
) -> RegistroChamadaIA:
    """
    Registra uma tentativa de chamada que
    apresentou erro.

    Não armazena mensagens brutas de erro,
    credenciais, perguntas ou documentos.
    """

    modelo = validar_modelo_monitorado(
        modelo
    )

    if not isinstance(erro, Exception):
        raise ErroMonitoramentoIA(
            "Objeto de erro inválido."
        )

    duracao = calcular_duracao_ms(
        inicio,
        fim=fim,
    )

    codigo = normalizar_codigo_erro(
        getattr(
            erro,
            "code",
            None,
        )
    )

    return RegistroChamadaIA(
        modelo=modelo,
        sucesso=False,
        duracao_ms=duracao,
        consumo=ConsumoTokens(),
        tipo_erro=type(erro).__name__,
        codigo_erro=codigo,
    )


def consumo_para_dicionario(
    consumo: ConsumoTokens,
) -> dict:
    """Converte os metadados de consumo."""

    return {
        "tokens_entrada": (
            consumo.tokens_entrada
        ),

        "tokens_saida": (
            consumo.tokens_saida
        ),

        "tokens_total": (
            consumo.tokens_total
        ),

        "tokens_pensamento": (
            consumo.tokens_pensamento
        ),

        "tokens_cache": (
            consumo.tokens_cache
        ),

        "possui_metadados": (
            consumo.possui_metadados
        ),
    }


def registro_para_dicionario(
    registro: RegistroChamadaIA,
) -> dict:
    """Prepara o registro para persistência futura."""

    return {
        "provedor": registro.provedor,
        "modelo": registro.modelo,
        "sucesso": registro.sucesso,
        "duracao_ms": registro.duracao_ms,

        "duracao_segundos": (
            registro.duracao_segundos
        ),

        "tipo_erro": registro.tipo_erro,
        "codigo_erro": registro.codigo_erro,

        "consumo": consumo_para_dicionario(
            registro.consumo
        ),
    }