import re
import unittest

from configuracoes_corporativas import ConfiguracaoCorporativa, razao_contraste
from tema_corporativo import cores_tema, tema_css


def criar(**cores) -> ConfiguracaoCorporativa:
    return ConfiguracaoCorporativa(empresa_id="e1", nome_comercial="Empresa", **cores)


PANDA = {"cor_primaria": "#FEE914", "cor_secundaria": "#09080F", "cor_destaque": "#01DFFD"}


class TestCoresTema(unittest.TestCase):
    def test_paleta_panda(self):
        cores = cores_tema(criar(**PANDA))
        self.assertEqual(cores.fundo, "#09080F")
        self.assertEqual(cores.texto, "#FFFFFF")
        self.assertEqual(cores.botao, "#FEE914")
        self.assertEqual(cores.texto_botao, "#000000")
        self.assertEqual(cores.titulo, "#FEE914")
        self.assertEqual(cores.destaque, "#01DFFD")

    def test_contraste_garantido_para_qualquer_paleta(self):
        niveis = ("#000000", "#09080F", "#777777", "#B0B0B0", "#FFFFFF", "#FEE914", "#1F4E79")
        for primaria in niveis:
            for secundaria in niveis:
                for destaque in niveis:
                    cores = cores_tema(
                        criar(cor_primaria=primaria, cor_secundaria=secundaria, cor_destaque=destaque)
                    )
                    with self.subTest(p=primaria, s=secundaria, d=destaque):
                        self.assertGreaterEqual(razao_contraste(cores.fundo, cores.texto), 4.5)
                        self.assertGreaterEqual(razao_contraste(cores.botao, cores.texto_botao), 4.5)
                        self.assertGreaterEqual(razao_contraste(cores.fundo, cores.destaque), 4.5)
                        # Título é texto grande: WCAG AA exige 3:1.
                        self.assertGreaterEqual(razao_contraste(cores.fundo, cores.titulo), 3)

    def test_cor_sem_contraste_cai_para_texto(self):
        cores = cores_tema(criar(cor_primaria="#0A0A0A", cor_secundaria="#000000", cor_destaque="#111111"))
        self.assertEqual(cores.titulo, cores.texto)
        self.assertEqual(cores.destaque, cores.texto)


class TestTemaCss(unittest.TestCase):
    def test_gera_apenas_um_bloco_style(self):
        css = tema_css(criar(**PANDA))
        self.assertTrue(css.startswith("<style>"))
        self.assertTrue(css.endswith("</style>"))
        self.assertEqual(css.count("<"), 2)

    def test_so_contem_cores_hex_validas(self):
        css = tema_css(criar(**PANDA))
        valores = re.findall(r":\s*([^;{}]+);", css)
        for valor in valores:
            with self.subTest(valor=valor):
                self.assertRegex(valor.replace(" !important", ""), r"^(#[0-9A-F]{6}|var\(--[a-z-]+\))$")

    def test_textos_da_empresa_nao_entram_no_css(self):
        css = tema_css(
            ConfiguracaoCorporativa(
                empresa_id="e1",
                nome_comercial="</style><script>x</script>",
                mensagem_boas_vindas="} body { display:none }",
                **PANDA,
            )
        )
        self.assertNotIn("script", css)
        self.assertNotIn("display", css)

    def test_exige_configuracao_validada(self):
        with self.assertRaises(TypeError):
            tema_css({"cor_primaria": "#FFFFFF"})


if __name__ == "__main__":
    unittest.main()
