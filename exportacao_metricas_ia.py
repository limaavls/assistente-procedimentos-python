import csv
import io
import re
import unicodedata

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from math import isfinite
from collections.abc import Mapping, Iterable


CODIFICACAO_CSV = "utf-8-sig"

DELIMITADOR_CSV = ";"

MIME_CSV = "text/csv; charset=utf-8"

LIMITE_LINHAS_EXPORTACAO = 100000

LIMITE_COLUNAS_EXPORTACAO = 200

CARACTERES_FORMULA = (
    "=",
    "+",
    "-",
    "@",
    "＝",
    "＋",
    "－",
    "＠",
)


class ErroExportacaoMetricasIA(ValueError):
    """Erro controlado de exportação de indicadores."""


@dataclass(frozen=True)
class ArquivoMetricasCSV:
    """
    Representa um relatório CSV pronto
    para download pelo painel administrativo.
    """

    nome_arquivo: str

    conteudo: bytes

    quantidade_linhas: int

    quantidade_colunas: int

    gerado_em_utc: datetime

    mime: str = MIME_CSV

    @property
    def tamanho_bytes(self) -> int:

        return len(self.conteudo)

    @property
    def tamanho_kib(self) -> float:

        return round(
            self.tamanho_bytes / 1024,
            2,
        )

    @property
    def possui_registros(self) -> bool:

        return self.quantidade_linhas > 0


def validar_texto_exportacao(
    valor,
    *,
    campo: str,
    limite: int = 160,
) -> str:

    if not isinstance(valor, str):

        raise ErroExportacaoMetricasIA(
            f"{campo} deve ser um texto."
        )

    valor = valor.strip()

    if not valor:

        raise ErroExportacaoMetricasIA(
            f"{campo} não pode ficar vazio."
        )

    if len(valor) > limite:

        raise ErroExportacaoMetricasIA(
            f"{campo} excede o limite permitido."
        )

    return valor


def normalizar_nome_arquivo(
    valor: str,
) -> str:
    """
    Gera um identificador seguro para
    utilização em nomes de arquivos.

    Remove acentos, separadores de caminhos
    e caracteres especiais.
    """

    valor = validar_texto_exportacao(
        valor,
        campo="Nome do arquivo",
        limite=300,
    )

    valor = unicodedata.normalize(
        "NFKD",
        valor,
    )

    valor = valor.encode(
        "ascii",
        errors="ignore",
    ).decode("ascii")

    valor = valor.lower()

    valor = re.sub(
        r"[^a-z0-9_-]+",
        "_",
        valor,
    )

    valor = re.sub(
        r"_+",
        "_",
        valor,
    )

    valor = valor.strip("_-")

    if not valor:

        return "relatorio"

    return valor[:80].rstrip("_-") or "relatorio"


def normalizar_data_utc(
    valor: datetime,
) -> datetime:

    if not isinstance(valor, datetime):

        raise ErroExportacaoMetricasIA(
            "Data de geração inválida."
        )

    if valor.tzinfo is None:

        valor = valor.replace(
            tzinfo=timezone.utc
        )

    return valor.astimezone(
        timezone.utc
    )


def gerar_nome_arquivo_csv(
    *,
    tipo_relatorio: str,
    empresa: str,
    periodo: str,
    gerado_em: datetime | None = None,
) -> str:
    """
    Gera um nome de arquivo identificando
    o relatório, a empresa e o período.
    """

    if gerado_em is None:

        gerado_em = datetime.now(
            timezone.utc
        )

    gerado_em = normalizar_data_utc(
        gerado_em
    )

    tipo = normalizar_nome_arquivo(
        tipo_relatorio
    )

    empresa = normalizar_nome_arquivo(
        empresa
    )

    periodo = normalizar_nome_arquivo(
        periodo
    )

    momento = gerado_em.strftime(
        "%Y%m%d_%H%M%S"
    )

    return (
        f"{tipo}_"
        f"{empresa}_"
        f"{periodo}_"
        f"{momento}_utc.csv"
    )


def proteger_formula_csv(
    valor: str,
) -> str:
    """
    Reduz o risco de interpretação de textos
    como fórmulas por aplicativos de planilha.

    A proteção é aplicada a conteúdos textuais,
    não a valores numéricos legítimos.
    """

    if not isinstance(valor, str):

        raise ErroExportacaoMetricasIA(
            "O conteúdo deve ser textual."
        )

    if "\x00" in valor:

        raise ErroExportacaoMetricasIA(
            "O conteúdo possui caractere inválido."
        )

    if not valor:

        return valor

    candidato = valor

    while candidato and (

        candidato[0].isspace()

        or unicodedata.category(
            candidato[0]
        ) in ("Cc", "Cf")
    ):

        candidato = candidato[1:]

    possui_formula = candidato.startswith(
        CARACTERES_FORMULA
    )

    possui_controle_inicial = (
        valor.startswith(
            ("\t", "\r", "\n")
        )
    )

    if (
        possui_formula
        or possui_controle_inicial
    ):

        return "'" + valor

    return valor


def formatar_decimal_csv(
    valor: Decimal,
) -> str:
    """
    Preserva a precisão decimal e utiliza
    vírgula como separador decimal.
    """

    if not isinstance(valor, Decimal):

        raise ErroExportacaoMetricasIA(
            "Valor decimal inválido."
        )

    if not valor.is_finite():

        raise ErroExportacaoMetricasIA(
            "Valor decimal não finito."
        )

    if abs(valor.adjusted()) > 1000:

        raise ErroExportacaoMetricasIA(
            "Magnitude decimal excede "
            "o limite permitido."
        )

    return format(
        valor,
        "f",
    ).replace(".", ",")


def formatar_valor_csv(
    valor,
) -> str:
    """
    Converte valores para o formato CSV.

    None representa informação ausente.

    Valores numéricos permanecem numéricos
    na representação textual do arquivo.

    Textos são protegidos contra a
    interpretação como fórmulas.
    """

    if valor is None:

        return ""

    if isinstance(valor, bool):

        return (
            "Sim"
            if valor
            else "Não"
        )

    if isinstance(valor, int):

        return str(valor)

    if isinstance(valor, Decimal):

        return formatar_decimal_csv(
            valor
        )

    if isinstance(valor, float):

        if not isfinite(valor):

            raise ErroExportacaoMetricasIA(
                "Valor numérico não finito."
            )

        return formatar_decimal_csv(
            Decimal(str(valor))
        )

    if isinstance(valor, datetime):

        return proteger_formula_csv(
            normalizar_data_utc(
                valor
            ).isoformat()
        )

    if isinstance(valor, date):

        return valor.isoformat()

    if isinstance(valor, str):

        return proteger_formula_csv(
            valor
        )

    raise ErroExportacaoMetricasIA(
        "Tipo de valor não suportado "
        "pela exportação CSV."
    )


def validar_colunas_csv(
    colunas: Iterable[str],
) -> tuple[str, ...]:

    if isinstance(
        colunas,
        (str, bytes),
    ):

        raise ErroExportacaoMetricasIA(
            "As colunas devem ser fornecidas "
            "como uma sequência."
        )

    try:

        resultado = tuple(colunas)

    except TypeError:

        raise ErroExportacaoMetricasIA(
            "Colunas inválidas."
        ) from None

    if not resultado:

        raise ErroExportacaoMetricasIA(
            "Informe pelo menos uma coluna."
        )

    if (
        len(resultado)
        > LIMITE_COLUNAS_EXPORTACAO
    ):

        raise ErroExportacaoMetricasIA(
            "Quantidade de colunas excede "
            "o limite permitido."
        )

    normalizadas = tuple(

        validar_texto_exportacao(

            coluna,

            campo="Nome da coluna",

            limite=200,
        )

        for coluna in resultado
    )

    if len(set(normalizadas)) != len(
        normalizadas
    ):

        raise ErroExportacaoMetricasIA(
            "Existem colunas duplicadas."
        )

    protegidas = tuple(

        proteger_formula_csv(coluna)

        for coluna in normalizadas
    )

    if len(set(protegidas)) != len(
        protegidas
    ):

        raise ErroExportacaoMetricasIA(
            "Existem colunas duplicadas "
            "após a proteção dos cabeçalhos."
        )

    return normalizadas


def identificar_colunas_csv(
    registros: list[dict],
) -> tuple[str, ...]:
    """
    Identifica as colunas preservando
    a ordem de primeira ocorrência.

    Também contempla registros que
    possuem campos adicionais.
    """

    colunas = {}

    for registro in registros:

        if not isinstance(
            registro,
            Mapping,
        ):

            raise ErroExportacaoMetricasIA(
                "Cada registro deve ser "
                "um dicionário."
            )

        for campo in registro:

            colunas.setdefault(
                campo,
                None,
            )

    return validar_colunas_csv(
        colunas.keys()
    )


def validar_limite_linhas(
    limite: int,
) -> int:

    if (

        isinstance(limite, bool)

        or not isinstance(limite, int)

        or limite <= 0

        or limite > LIMITE_LINHAS_EXPORTACAO
    ):

        raise ErroExportacaoMetricasIA(
            "Limite de exportação inválido."
        )

    return limite


def preparar_registros_csv(
    registros: Iterable[Mapping],
    *,
    limite_linhas: int = LIMITE_LINHAS_EXPORTACAO,
) -> list[dict]:
    """
    Valida os registros e controla a
    quantidade máxima de linhas.

    Não modifica os registros originais.
    """

    limite_linhas = validar_limite_linhas(
        limite_linhas
    )

    if isinstance(
        registros,
        (str, bytes, Mapping),
    ):

        raise ErroExportacaoMetricasIA(
            "Os registros devem ser "
            "uma coleção de dicionários."
        )

    try:

        iterador = iter(registros)

    except TypeError:

        raise ErroExportacaoMetricasIA(
            "Registros inválidos."
        ) from None

    resultado = []

    for registro in iterador:

        if len(resultado) >= limite_linhas:

            raise ErroExportacaoMetricasIA(
                "A quantidade de registros excede "
                "o limite da exportação. "
                "Reduza o período selecionado."
            )

        if not isinstance(
            registro,
            Mapping,
        ):

            raise ErroExportacaoMetricasIA(
                "Cada registro deve ser "
                "um dicionário."
            )

        linha = {}

        for campo, valor in registro.items():

            campo = validar_texto_exportacao(
                campo,
                campo="Nome do campo",
                limite=200,
            )

            if campo in linha:

                raise ErroExportacaoMetricasIA(
                    "Existem campos duplicados "
                    "no registro."
                )

            linha[campo] = valor

        if len(linha) > LIMITE_COLUNAS_EXPORTACAO:

            raise ErroExportacaoMetricasIA(
                "Quantidade de campos excede "
                "o limite permitido."
            )

        resultado.append(linha)

    return resultado


def gerar_conteudo_csv(
    registros: Iterable[Mapping],
    *,
    colunas: Iterable[str] | None = None,
    limite_linhas: int = LIMITE_LINHAS_EXPORTACAO,
) -> tuple[bytes, int, int]:
    """
    Gera um CSV em memória.

    Características:

    - UTF-8 com BOM.
    - Separador ponto e vírgula.
    - Vírgula decimal.
    - Campos entre aspas.
    - Proteção de conteúdos textuais.
    - Preservação de valores ausentes.
    - Limite de registros por exportação.
    """

    registros = preparar_registros_csv(

        registros,

        limite_linhas=limite_linhas,
    )

    if colunas is None:

        if not registros:

            raise ErroExportacaoMetricasIA(
                "Informe as colunas para gerar "
                "um relatório sem registros."
            )

        colunas = identificar_colunas_csv(
            registros
        )

    else:

        colunas = validar_colunas_csv(
            colunas
        )

    campos_permitidos = set(colunas)

    with io.StringIO(
        newline=""
    ) as buffer:

        escritor = csv.writer(

            buffer,

            delimiter=DELIMITADOR_CSV,

            quoting=csv.QUOTE_ALL,

            lineterminator="\r\n",
        )

        escritor.writerow([

            proteger_formula_csv(coluna)

            for coluna in colunas
        ])

        for registro in registros:

            campos_extras = (
                set(registro)
                - campos_permitidos
            )

            if campos_extras:

                raise ErroExportacaoMetricasIA(
                    "O registro possui campos "
                    "não previstos nas colunas "
                    "da exportação."
                )

            escritor.writerow([

                formatar_valor_csv(
                    registro.get(coluna)
                )

                for coluna in colunas
            ])

        conteudo = buffer.getvalue().encode(
            CODIFICACAO_CSV
        )

    return (

        conteudo,

        len(registros),

        len(colunas),
    )


def gerar_arquivo_metricas_csv(
    registros: Iterable[Mapping],
    *,
    tipo_relatorio: str,
    empresa: str,
    periodo: str,
    colunas: Iterable[str] | None = None,
    limite_linhas: int = LIMITE_LINHAS_EXPORTACAO,
    gerado_em: datetime | None = None,
) -> ArquivoMetricasCSV:
    """
    Gera um relatório CSV completo.

    Não cria arquivos no disco e não
    realiza consultas ao banco de dados.

    A autorização para acessar os registros
    deve ser verificada antes da exportação.
    """

    if gerado_em is None:

        gerado_em = datetime.now(
            timezone.utc
        )

    gerado_em = normalizar_data_utc(
        gerado_em
    )

    nome_arquivo = gerar_nome_arquivo_csv(

        tipo_relatorio=tipo_relatorio,

        empresa=empresa,

        periodo=periodo,

        gerado_em=gerado_em,
    )

    conteudo, linhas, quantidade_colunas = (
        gerar_conteudo_csv(

            registros,

            colunas=colunas,

            limite_linhas=limite_linhas,
        )
    )

    return ArquivoMetricasCSV(

        nome_arquivo=nome_arquivo,

        conteudo=conteudo,

        quantidade_linhas=linhas,

        quantidade_colunas=(
            quantidade_colunas
        ),

        gerado_em_utc=gerado_em,
    )


def metricas_csv_para_dicionario(
    arquivo: ArquivoMetricasCSV,
) -> dict:
    """
    Retorna os metadados do relatório,
    sem incluir seu conteúdo binário.
    """

    if not isinstance(
        arquivo,
        ArquivoMetricasCSV,
    ):

        raise ErroExportacaoMetricasIA(
            "Arquivo de métricas inválido."
        )

    return {

        "nome_arquivo": (
            arquivo.nome_arquivo
        ),

        "quantidade_linhas": (
            arquivo.quantidade_linhas
        ),

        "quantidade_colunas": (
            arquivo.quantidade_colunas
        ),

        "tamanho_bytes": (
            arquivo.tamanho_bytes
        ),

        "tamanho_kib": (
            arquivo.tamanho_kib
        ),

        "possui_registros": (
            arquivo.possui_registros
        ),

        "gerado_em_utc": (
            arquivo.gerado_em_utc.isoformat()
        ),

        "mime": arquivo.mime,

        "codificacao": CODIFICACAO_CSV,

        "delimitador": DELIMITADOR_CSV,
    }