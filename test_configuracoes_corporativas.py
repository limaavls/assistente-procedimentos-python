import dataclasses
import unittest

from configuracoes_corporativas import (
    COR_TEXTO_BRANCO,
    COR_TEXTO_PRETO,
    LIMITE_NOME_COMERCIAL,
    ConfiguracaoCorporativa,
    ErroConfiguracaoCorporativa,
    cor_texto_legivel,
    luminancia_relativa,
    normalizar_cor_hex,
    razao_contraste,
)


def criar(**alteracoes) -> ConfiguracaoCorporativa:
    dados = {
        "empresa_id": "empresa-1",
        "nome_comercial": "Empresa Exemplo",
    }
    dados.update(alteracoes)
    return ConfiguracaoCorporativa(**dados)


class TestCores(unittest.TestCase):
    def test_normaliza_para_maiusculas(self):
        self.assertEqual(normalizar_cor_hex(" #1f4e79 "), "#1F4E79")

    def test_rejeita_formatos_invalidos(self):
        for valor in (
            "1F4E79", "#FFF", "#GGGGGG", "#1F4E7", "#1F4E799",
            "#1F4E79\nX", "red", "", None, 123,
            "#1F4E79;background:url(x)",
        ):
            with self.subTest(valor=valor):
                with self.assertRaises(ErroConfiguracaoCorporativa):
                    normalizar_cor_hex(valor)

    def test_luminancia_dos_extremos(self):
        self.assertAlmostEqual(luminancia_relativa("#000000"), 0.0)
        self.assertAlmostEqual(luminancia_relativa("#FFFFFF"), 1.0)

    def test_contraste_preto_e_branco_e_21(self):
        self.assertAlmostEqual(
            razao_contraste("#000000", "#FFFFFF"), 21.0
        )
        self.assertAlmostEqual(
            razao_contraste("#FFFFFF", "#000000"), 21.0
        )

    def test_contraste_de_cor_igual_e_1(self):
        self.assertAlmostEqual(razao_contraste("#777777", "#777777"), 1.0)

    def test_texto_legivel(self):
        self.assertEqual(cor_texto_legivel("#1F4E79"), COR_TEXTO_BRANCO)
        self.assertEqual(cor_texto_legivel("#FFFF00"), COR_TEXTO_PRETO)

    def test_texto_escolhido_sempre_atinge_aa(self):
        # 4,5:1 é o mínimo WCAG AA para texto normal.
        for nivel in range(0, 256, 3):
            cor = f"#{nivel:02X}{nivel:02X}{nivel:02X}"
            with self.subTest(cor=cor):
                self.assertGreaterEqual(
                    razao_contraste(cor, cor_texto_legivel(cor)), 4.5
                )


class TestConfiguracaoCorporativa(unittest.TestCase):
    def test_valores_padrao_validos(self):
        configuracao = criar()
        self.assertEqual(configuracao.nome_comercial, "Empresa Exemplo")
        self.assertTrue(configuracao.nome_assistente)
        self.assertTrue(configuracao.fontes_expandidas is False)

    def test_normaliza_textos_e_cores(self):
        configuracao = criar(
            nome_comercial="  Empresa Exemplo  ",
            cor_primaria="#abcdef",
        )
        self.assertEqual(configuracao.nome_comercial, "Empresa Exemplo")
        self.assertEqual(configuracao.cor_primaria, "#ABCDEF")

    def test_e_imutavel(self):
        configuracao = criar()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            configuracao.nome_comercial = "Outra"

    def test_para_dict(self):
        dados = criar().para_dict()
        self.assertEqual(dados["empresa_id"], "empresa-1")
        self.assertEqual(
            set(dados),
            {campo.name for campo in dataclasses.fields(ConfiguracaoCorporativa)},
        )

    def test_rejeita_obrigatorios_vazios(self):
        for campo in ("empresa_id", "nome_comercial", "nome_assistente"):
            for valor in ("", "   ", None):
                with self.subTest(campo=campo, valor=valor):
                    with self.assertRaises(ErroConfiguracaoCorporativa):
                        criar(**{campo: valor})

    def test_rejeita_texto_acima_do_limite(self):
        criar(nome_comercial="a" * LIMITE_NOME_COMERCIAL)
        with self.assertRaises(ErroConfiguracaoCorporativa):
            criar(nome_comercial="a" * (LIMITE_NOME_COMERCIAL + 1))

    def test_rejeita_caracteres_de_controle(self):
        for campo, valor in (
            ("nome_comercial", "Empresa\x00"),
            ("nome_assistente", "Assistente\nX"),
            ("mensagem_boas_vindas", "Olá\x1b[31m"),
        ):
            with self.subTest(campo=campo):
                with self.assertRaises(ErroConfiguracaoCorporativa):
                    criar(**{campo: valor})

    def test_aceita_quebra_de_linha_em_textos_longos(self):
        configuracao = criar(descricao="Linha 1\nLinha 2")
        self.assertEqual(configuracao.descricao, "Linha 1\nLinha 2")

    def test_descricao_vazia_vira_none(self):
        self.assertIsNone(criar(descricao="   ").descricao)

    def test_rejeita_preferencia_nao_booleana(self):
        for valor in ("false", 0, 1, None):
            with self.subTest(valor=valor):
                with self.assertRaises(ErroConfiguracaoCorporativa):
                    criar(fontes_expandidas=valor)

    def test_rejeita_cor_invalida(self):
        with self.assertRaises(ErroConfiguracaoCorporativa):
            criar(cor_destaque="javascript:alert(1)")


if __name__ == "__main__":
    unittest.main()
