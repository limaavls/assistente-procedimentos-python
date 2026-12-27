"""
Validação e reprocessamento de logotipos (subetapa 8.4).

O arquivo enviado nunca é guardado como veio: a imagem é decodificada
e gravada de novo como PNG, o que descarta metadados e qualquer
conteúdo extra. SVG, GIF e URLs externas não são aceitos.
"""

import hashlib
import io
import warnings
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError


class ErroLogotipo(ValueError):
    """Erro controlado do processamento de logotipos."""


LIMITE_BYTES = 2 * 1024 * 1024
LIMITE_PIXELS_ENTRADA = 16_000_000
LADO_MAXIMO_SAIDA = 512

_ASSINATURAS = {
    "PNG": lambda d: d.startswith(b"\x89PNG\r\n\x1a\n"),
    "JPEG": lambda d: d.startswith(b"\xff\xd8\xff"),
    "WEBP": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP",
}


@dataclass(frozen=True)
class LogotipoProcessado:
    conteudo: bytes  # sempre PNG
    largura: int
    altura: int
    sha256: str


def processar_logotipo(dados: bytes) -> LogotipoProcessado:
    if not isinstance(dados, (bytes, bytearray)):
        raise ErroLogotipo("Arquivo de logotipo inválido.")
    dados = bytes(dados)
    if not dados:
        raise ErroLogotipo("Arquivo de logotipo vazio.")
    if len(dados) > LIMITE_BYTES:
        raise ErroLogotipo("Logotipo excede o tamanho máximo de 2 MB.")

    # A assinatura real decide o formato; nome e MIME do navegador não contam.
    formato = next((f for f, confere in _ASSINATURAS.items() if confere(dados)), None)
    if formato is None:
        raise ErroLogotipo("Use um logotipo PNG, JPEG ou WebP.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(dados), formats=[formato]) as original:
                largura, altura = original.size
                # Image.open só lê o cabeçalho: checar antes de decodificar.
                if largura * altura > LIMITE_PIXELS_ENTRADA:
                    raise ErroLogotipo("Logotipo com dimensões excessivas.")
                if getattr(original, "n_frames", 1) > 1:
                    raise ErroLogotipo("Logotipos animados não são aceitos.")
                original.load()
                limpa = original.convert("RGBA")
    except ErroLogotipo:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError,
            Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise ErroLogotipo("Não foi possível ler o logotipo.") from None

    limpa.thumbnail((LADO_MAXIMO_SAIDA, LADO_MAXIMO_SAIDA))
    saida = io.BytesIO()
    limpa.save(saida, format="PNG", optimize=True)
    conteudo = saida.getvalue()
    return LogotipoProcessado(
        conteudo=conteudo,
        largura=limpa.width,
        altura=limpa.height,
        sha256=hashlib.sha256(conteudo).hexdigest(),
    )
