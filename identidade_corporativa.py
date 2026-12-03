"""
Textos de identidade da empresa prontos para exibição (subetapa 8.3).

Os textos vêm do administrador e são dados não confiáveis: tudo que vai
para st.title/st.caption/st.markdown passa por escapar_markdown, para
que links, imagens externas, HTML, LaTeX e diretivas do Streamlit
(:red[...], :material/...:) apareçam como texto literal.
"""

from dataclasses import dataclass

from configuracoes_corporativas import ConfiguracaoCorporativa

# Pontuação ASCII que o Markdown do Streamlit pode interpretar.
CARACTERES_MARKDOWN = frozenset("\\`*_{}[]()<>#+-.!|~:$=&\"'")


def escapar_markdown(texto: str) -> str:
    if not isinstance(texto, str):
        raise TypeError("texto deve ser str.")
    return "".join("\\" + c if c in CARACTERES_MARKDOWN else c for c in texto)


def _escapar_multilinha(texto: str) -> str:
    # Dois espaços antes da quebra mantêm a linha no Markdown.
    return "  \n".join(escapar_markdown(linha) for linha in texto.split("\n"))


@dataclass(frozen=True)
class TextosIdentidade:
    titulo_pagina: str  # texto puro, para st.set_page_config
    titulo: str
    subtitulo: str
    descricao: str | None
    boas_vindas: str


def textos_identidade(configuracao: ConfiguracaoCorporativa) -> TextosIdentidade:
    if not isinstance(configuracao, ConfiguracaoCorporativa):
        raise TypeError("configuracao deve ser ConfiguracaoCorporativa.")
    return TextosIdentidade(
        titulo_pagina=f"{configuracao.nome_assistente} · {configuracao.nome_comercial}",
        titulo=escapar_markdown(configuracao.nome_comercial),
        subtitulo=escapar_markdown(configuracao.nome_assistente),
        descricao=(
            _escapar_multilinha(configuracao.descricao)
            if configuracao.descricao
            else None
        ),
        boas_vindas=_escapar_multilinha(configuracao.mensagem_boas_vindas),
    )
