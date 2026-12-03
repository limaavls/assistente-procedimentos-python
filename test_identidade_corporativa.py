import re
import unittest

from configuracoes_corporativas import ConfiguracaoCorporativa
from identidade_corporativa import (
    CARACTERES_MARKDOWN,
    escapar_markdown,
    textos_identidade,
)


def criar(**alteracoes) -> ConfiguracaoCorporativa:
    dados = {"empresa_id": "empresa-1", "nome_comercial": "Empresa Exemplo"}
    dados.update(alteracoes)
    return ConfiguracaoCorporativa(**dados)


def sem_escape(texto: str) -> list[str]:
    """Caracteres de Markdown que ficaram sem barra antes."""
    soltos = []
    i = 0
    while i < len(texto):
        if texto[i] == "\\":
            i += 2
            continue
        if texto[i] in CARACTERES_MARKDOWN:
            soltos.append(texto[i])
        i += 1
    return soltos


class TestEscaparMarkdown(unittest.TestCase):
    def test_texto_comum_nao_muda(self):
        self.assertEqual(escapar_markdown("Empresa Ação 2026"), "Empresa Ação 2026")

    def test_neutraliza_construcoes_perigosas(self):
        for texto in (
            "[clique](javascript:alert(1))",
            "![rastreio](https://exemplo.invalid/pixel.png)",
            "<script>alert(1)</script>",
            ":red[alerta] :material/warning:",
            "$\\frac{1}{0}$",
            "**negrito** _itálico_ `código` ~~riscado~~",
            "# Título | tabela |",
            "\\[já escapado\\]",
        ):
            with self.subTest(texto=texto):
                self.assertEqual(sem_escape(escapar_markdown(texto)), [])

    def test_preserva_conteudo_ao_remover_barras(self):
        texto = "[a](b) <c> 1.5 * 2 \\ fim"
        escapado = escapar_markdown(texto)
        self.assertEqual(re.sub(r"\\(.)", r"\1", escapado), texto)

    def test_rejeita_nao_texto(self):
        with self.assertRaises(TypeError):
            escapar_markdown(None)


class TestTextosIdentidade(unittest.TestCase):
    def test_monta_textos_escapados(self):
        textos = textos_identidade(
            criar(
                nome_comercial="ACME [Oficial](https://x.invalid)",
                nome_assistente="Assistente *POP*",
                descricao="Linha 1\nLinha <2>",
                mensagem_boas_vindas="Olá, :red[equipe]!",
            )
        )
        for valor in (textos.titulo, textos.subtitulo, textos.descricao, textos.boas_vindas):
            with self.subTest(valor=valor):
                self.assertEqual(sem_escape(valor), [])
        self.assertIn("ACME", textos.titulo)
        self.assertIn("  \n", textos.descricao)

    def test_titulo_da_pagina_e_texto_puro(self):
        textos = textos_identidade(criar(nome_assistente="Assistente"))
        self.assertEqual(textos.titulo_pagina, "Assistente · Empresa Exemplo")

    def test_sem_descricao(self):
        self.assertIsNone(textos_identidade(criar()).descricao)

    def test_exige_configuracao_validada(self):
        with self.assertRaises(TypeError):
            textos_identidade({"nome_comercial": "x"})


if __name__ == "__main__":
    unittest.main()
