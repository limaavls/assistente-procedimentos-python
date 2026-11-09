from dataclasses import dataclass
from pathlib import Path

from importacao import (
    FORMATOS_ACEITOS,
    MAX_BYTES,
    ErroImportacao,
    extrair_texto,
)


class ErroImportacaoCorporativa(ValueError):
    """Erro controlado da importação documental corporativa."""


@dataclass(frozen=True)
class PreviaVersaoCorporativa:
    """
    Resultado local da extração de um arquivo antes
    da criação de uma nova versão documental.
    """

    nome_arquivo: str
    extensao: str
    tamanho_bytes: int

    texto_extraido: str
    usou_ocr: bool


def tipos_upload_streamlit() -> tuple[str, ...]:
    """
    Converte as extensões aceitas pelo motor de importação
    para o formato usado por st.file_uploader().
    """
    return tuple(
        sorted(
            extensao.lstrip(".")
            for extensao
            in FORMATOS_ACEITOS
        )
    )


def normalizar_nome_arquivo(
    nome: str,
) -> str:
    """
    Remove qualquer caminho enviado pelo cliente e mantém
    somente o nome do arquivo.
    """
    if (
        not isinstance(
            nome,
            str,
        )
        or not nome.strip()
    ):
        raise ErroImportacaoCorporativa(
            "Nome do arquivo inválido."
        )

    nome = (
        Path(
            nome.replace(
                "\\",
                "/",
            )
        )
        .name
        .strip()
    )

    if not nome:
        raise ErroImportacaoCorporativa(
            "Nome do arquivo inválido."
        )

    return nome[
        :255
    ]


def texto_usou_ocr(
    texto: str,
) -> bool:
    """
    O extrator existente marca localmente os trechos
    processados por OCR com [Extração: OCR].
    """
    if not isinstance(
        texto,
        str,
    ):
        return False

    return (
        "[Extração: OCR]"
        in texto
    )


def preparar_previa_versao(
    nome: str,
    dados: bytes,
) -> PreviaVersaoCorporativa:
    """
    Extrai o conteúdo de um arquivo para revisão.

    Nenhuma versão é criada no banco nesta etapa.
    Nenhum arquivo é enviado ao Gemini.
    """
    nome = normalizar_nome_arquivo(
        nome
    )

    if not isinstance(
        dados,
        bytes,
    ):
        raise ErroImportacaoCorporativa(
            "Conteúdo do arquivo inválido."
        )

    if not dados:
        raise ErroImportacaoCorporativa(
            "O arquivo está vazio."
        )

    if len(
        dados
    ) > MAX_BYTES:
        raise ErroImportacaoCorporativa(
            "O arquivo deve ter no máximo 5 MiB."
        )

    extensao = (
        Path(
            nome
        )
        .suffix
        .lower()
    )

    if extensao not in FORMATOS_ACEITOS:
        raise ErroImportacaoCorporativa(
            "Formato de arquivo não suportado."
        )

    try:
        texto = extrair_texto(
            nome,
            dados,
        )

    except ErroImportacao as erro:
        raise ErroImportacaoCorporativa(
            str(
                erro
            )
        ) from erro

    texto = texto.strip()

    if not texto:
        raise ErroImportacaoCorporativa(
            "O arquivo não possui texto utilizável."
        )

    return PreviaVersaoCorporativa(
        nome_arquivo=nome,
        extensao=extensao,
        tamanho_bytes=len(
            dados
        ),
        texto_extraido=texto,
        usou_ocr=texto_usou_ocr(
            texto
        ),
    )