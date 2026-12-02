"""
Tema de cores da empresa para o Streamlit (subetapa 8.5).

O CSS é montado só a partir das cores já validadas (#RRGGBB) e de
seletores fixos deste módulo. Nenhum texto da empresa entra no CSS.
Cada combinação de cores tem contraste mínimo garantido: quando a cor
escolhida não atinge o mínimo sobre o fundo, usa-se a cor do texto.
"""

from dataclasses import dataclass

from configuracoes_corporativas import (
    ConfiguracaoCorporativa,
    cor_texto_legivel,
    normalizar_cor_hex,
    razao_contraste,
)

CONTRASTE_TEXTO = 4.5  # WCAG AA, texto normal
CONTRASTE_TITULO = 3.0  # WCAG AA, texto grande


@dataclass(frozen=True)
class CoresTema:
    fundo: str
    texto: str
    titulo: str
    destaque: str
    botao: str
    texto_botao: str


def _ou_texto(cor: str, fundo: str, texto: str, minimo: float) -> str:
    return cor if razao_contraste(cor, fundo) >= minimo else texto


def cores_tema(configuracao: ConfiguracaoCorporativa) -> CoresTema:
    if not isinstance(configuracao, ConfiguracaoCorporativa):
        raise TypeError("configuracao deve ser ConfiguracaoCorporativa.")
    fundo = configuracao.cor_secundaria
    texto = cor_texto_legivel(fundo)
    return CoresTema(
        fundo=fundo,
        texto=texto,
        titulo=_ou_texto(configuracao.cor_primaria, fundo, texto, CONTRASTE_TITULO),
        destaque=_ou_texto(configuracao.cor_destaque, fundo, texto, CONTRASTE_TEXTO),
        botao=configuracao.cor_primaria,
        texto_botao=cor_texto_legivel(configuracao.cor_primaria),
    )


def tema_css(configuracao: ConfiguracaoCorporativa) -> str:
    """Bloco <style> para st.markdown(..., unsafe_allow_html=True)."""
    cores = cores_tema(configuracao)
    # Defesa em profundidade: revalida tudo que vai ser interpolado.
    v = {nome: normalizar_cor_hex(valor) for nome, valor in vars(cores).items()}
    # shortcut: seletores data-testid do Streamlit podem mudar entre versões;
    # revalidar visualmente ao atualizar o Streamlit.
    return (
        "<style>"
        f":root{{--marca-fundo:{v['fundo']};--marca-texto:{v['texto']};"
        f"--marca-titulo:{v['titulo']};--marca-destaque:{v['destaque']};"
        f"--marca-botao:{v['botao']};--marca-texto-botao:{v['texto_botao']};}}"
        '[data-testid="stApp"],[data-testid="stHeader"],[data-testid="stBottomBlockContainer"]'
        "{background-color:var(--marca-fundo);color:var(--marca-texto);}"
        '[data-testid="stSidebar"],[data-testid="stBottom"] > div'
        "{background-color:var(--marca-fundo);}"
        # Fora de botões: eles mantêm as cores do tema base do Streamlit.
        '[data-testid="stMarkdownContainer"]:not(button *),'
        '[data-testid="stCaptionContainer"]:not(button *)'
        "{color:var(--marca-texto);}"
        "h1,h2,h3{color:var(--marca-titulo) !important;}"
        'a,[data-testid="stMarkdownContainer"] a{color:var(--marca-destaque);}'
        'button[kind="primary"]{background-color:var(--marca-botao);'
        "border-color:var(--marca-botao);}"
        'button[kind="primary"],button[kind="primary"] *'
        "{color:var(--marca-texto-botao) !important;}"
        "</style>"
    )
