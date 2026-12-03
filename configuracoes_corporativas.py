"""
Configuração visual e textual de cada empresa (subetapa 8.1).

Só apresentação: nada aqui altera permissões, citações ou auditoria.
Os textos são guardados crus; quem renderizar HTML precisa escapá-los.
"""

import re
from dataclasses import asdict, dataclass


class ErroConfiguracaoCorporativa(ValueError):
    """Erro controlado das configurações corporativas."""


LIMITE_EMPRESA_ID = 36  # String(36) de empresas.id em modelos.py
LIMITE_NOME_COMERCIAL = 160
LIMITE_NOME_ASSISTENTE = 80
LIMITE_MENSAGEM_BOAS_VINDAS = 500
LIMITE_DESCRICAO = 1000

COR_TEXTO_PRETO = "#000000"
COR_TEXTO_BRANCO = "#FFFFFF"

_PADRAO_COR_HEX = re.compile(r"#[0-9A-F]{6}")
# Controles C0/C1 e DEL; \n e \t só são aceitos em textos longos.
_CONTROLES = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_CONTROLES_LINHA_UNICA = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def normalizar_cor_hex(valor: object) -> str:
    """Aceita apenas #RRGGBB e devolve em maiúsculas."""
    if not isinstance(valor, str):
        raise ErroConfiguracaoCorporativa("Cor deve ser texto no formato #RRGGBB.")
    cor = valor.strip().upper()
    if not _PADRAO_COR_HEX.fullmatch(cor):
        raise ErroConfiguracaoCorporativa("Cor deve estar no formato #RRGGBB.")
    return cor


def luminancia_relativa(cor: str) -> float:
    """Luminância relativa WCAG 2.x, entre 0 e 1."""
    cor = normalizar_cor_hex(cor)
    canais = []
    for inicio in (1, 3, 5):
        c = int(cor[inicio:inicio + 2], 16) / 255
        canais.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = canais
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razao_contraste(cor_a: str, cor_b: str) -> float:
    """Razão de contraste WCAG, entre 1 e 21."""
    claro, escuro = sorted(
        (luminancia_relativa(cor_a), luminancia_relativa(cor_b)), reverse=True
    )
    return (claro + 0.05) / (escuro + 0.05)


def cor_texto_legivel(cor_fundo: str) -> str:
    """Preto ou branco, o que tiver mais contraste com o fundo (sempre >= 4,5:1)."""
    if razao_contraste(cor_fundo, COR_TEXTO_PRETO) >= razao_contraste(
        cor_fundo, COR_TEXTO_BRANCO
    ):
        return COR_TEXTO_PRETO
    return COR_TEXTO_BRANCO


def _normalizar_texto(
    valor: object, campo: str, limite: int, *, obrigatorio: bool, multilinha: bool
) -> str | None:
    if valor is None and not obrigatorio:
        return None
    if not isinstance(valor, str):
        raise ErroConfiguracaoCorporativa(f"{campo} deve ser texto.")
    texto = valor.strip()
    if not texto:
        if obrigatorio:
            raise ErroConfiguracaoCorporativa(f"{campo} é obrigatório.")
        return None
    if len(texto) > limite:
        raise ErroConfiguracaoCorporativa(
            f"{campo} excede o limite de {limite} caracteres."
        )
    proibidos = _CONTROLES if multilinha else _CONTROLES_LINHA_UNICA
    if proibidos.search(texto):
        raise ErroConfiguracaoCorporativa(f"{campo} contém caracteres inválidos.")
    return texto


@dataclass(frozen=True)
class ConfiguracaoCorporativa:
    """Identidade de uma empresa. Valida e normaliza ao ser criada."""

    empresa_id: str
    nome_comercial: str
    nome_assistente: str = "Assistente de Procedimentos"
    cor_primaria: str = "#1F4E79"
    cor_secundaria: str = "#F2F2F2"
    cor_destaque: str = "#C55A11"
    mensagem_boas_vindas: str = (
        "Olá! Pergunte sobre os procedimentos da empresa."
    )
    descricao: str | None = None
    # Só a forma de exibir: fontes e histórico continuam sempre acessíveis.
    fontes_expandidas: bool = False
    historico_expandido: bool = True  # padrão = comportamento original do chat

    def __post_init__(self) -> None:
        textos = (
            ("empresa_id", LIMITE_EMPRESA_ID, True, False),
            ("nome_comercial", LIMITE_NOME_COMERCIAL, True, False),
            ("nome_assistente", LIMITE_NOME_ASSISTENTE, True, False),
            ("mensagem_boas_vindas", LIMITE_MENSAGEM_BOAS_VINDAS, True, True),
            ("descricao", LIMITE_DESCRICAO, False, True),
        )
        for campo, limite, obrigatorio, multilinha in textos:
            valor = _normalizar_texto(
                getattr(self, campo), campo, limite,
                obrigatorio=obrigatorio, multilinha=multilinha,
            )
            object.__setattr__(self, campo, valor)

        for campo in ("cor_primaria", "cor_secundaria", "cor_destaque"):
            object.__setattr__(self, campo, normalizar_cor_hex(getattr(self, campo)))

        for campo in ("fontes_expandidas", "historico_expandido"):
            if not isinstance(getattr(self, campo), bool):
                raise ErroConfiguracaoCorporativa(f"{campo} deve ser verdadeiro ou falso.")

    def para_dict(self) -> dict:
        return asdict(self)
