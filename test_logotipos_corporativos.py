import io
import unittest

from PIL import Image

from logotipos_corporativos import (
    LADO_MAXIMO_SAIDA,
    LIMITE_BYTES,
    ErroLogotipo,
    processar_logotipo,
)


def imagem(formato="PNG", tamanho=(64, 32), modo="RGBA", **opcoes) -> bytes:
    saida = io.BytesIO()
    cor = 10 if modo in ("L", "P") else (10, 20, 30)
    Image.new(modo, tamanho, cor).save(saida, format=formato, **opcoes)
    return saida.getvalue()


class TestProcessarLogotipo(unittest.TestCase):
    def test_aceita_png_jpeg_webp_e_sempre_devolve_png(self):
        for formato, modo in (("PNG", "RGBA"), ("JPEG", "RGB"), ("WEBP", "RGBA")):
            with self.subTest(formato=formato):
                logotipo = processar_logotipo(imagem(formato, modo=modo))
                self.assertTrue(logotipo.conteudo.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertEqual((logotipo.largura, logotipo.altura), (64, 32))
                self.assertEqual(len(logotipo.sha256), 64)

    def test_reduz_imagem_grande_mantendo_proporcao(self):
        logotipo = processar_logotipo(imagem(tamanho=(2000, 1000)))
        self.assertEqual(logotipo.largura, LADO_MAXIMO_SAIDA)
        self.assertEqual(logotipo.altura, LADO_MAXIMO_SAIDA // 2)

    def test_remove_metadados(self):
        exif = Image.Exif()
        exif[0x010E] = "segredo da empresa"  # ImageDescription
        original = imagem("JPEG", modo="RGB", exif=exif.tobytes())
        self.assertIn(b"segredo da empresa", original)
        self.assertNotIn(b"segredo da empresa", processar_logotipo(original).conteudo)

    def test_rejeita_formatos_nao_permitidos(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
        for dados in (imagem("GIF", modo="P"), imagem("BMP", modo="RGB"), svg, b"texto qualquer"):
            with self.subTest(inicio=dados[:8]):
                with self.assertRaises(ErroLogotipo):
                    processar_logotipo(dados)

    def test_rejeita_assinatura_que_nao_confere(self):
        # Cabeçalho PNG seguido de um GIF: assinatura e conteúdo divergem.
        with self.assertRaises(ErroLogotipo):
            processar_logotipo(b"\x89PNG\r\n\x1a\n" + imagem("GIF", modo="P"))

    def test_rejeita_arquivo_corrompido(self):
        with self.assertRaises(ErroLogotipo):
            processar_logotipo(imagem()[:60])

    def test_rejeita_arquivo_vazio_ou_grande_demais(self):
        for dados in (b"", b"\x89PNG\r\n\x1a\n" + b"0" * LIMITE_BYTES):
            with self.subTest(tamanho=len(dados)):
                with self.assertRaises(ErroLogotipo):
                    processar_logotipo(dados)

    def test_rejeita_dimensoes_excessivas_sem_decodificar(self):
        # Bomba de descompressão: poucos bytes, muitos pixels.
        dados = imagem(tamanho=(10000, 10000), modo="L", optimize=True)
        self.assertLess(len(dados), LIMITE_BYTES)
        with self.assertRaises(ErroLogotipo):
            processar_logotipo(dados)

    def test_rejeita_imagem_animada(self):
        saida = io.BytesIO()
        quadros = [Image.new("RGBA", (8, 8), cor) for cor in ((255, 0, 0, 255), (0, 255, 0, 255))]
        quadros[0].save(saida, format="WEBP", save_all=True, append_images=quadros[1:])
        with self.assertRaises(ErroLogotipo):
            processar_logotipo(saida.getvalue())

    def test_rejeita_tipo_errado(self):
        with self.assertRaises(ErroLogotipo):
            processar_logotipo("não são bytes")


if __name__ == "__main__":
    unittest.main()
