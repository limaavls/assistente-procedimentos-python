import unittest
from unittest.mock import patch

import importacao_corporativa as ic


class TestImportacaoCorporativa(
    unittest.TestCase
):

    def test_tipos_upload_incluem_documentos(self):
        tipos = (
            ic.tipos_upload_streamlit()
        )

        self.assertIn(
            "txt",
            tipos,
        )

        self.assertIn(
            "pdf",
            tipos,
        )

        self.assertIn(
            "docx",
            tipos,
        )

    def test_tipos_upload_incluem_imagens(self):
        tipos = (
            ic.tipos_upload_streamlit()
        )

        self.assertIn(
            "png",
            tipos,
        )

        self.assertIn(
            "jpg",
            tipos,
        )

        self.assertIn(
            "jpeg",
            tipos,
        )

    def test_normaliza_nome_windows(self):
        resultado = (
            ic.normalizar_nome_arquivo(
                (
                    "C:\\Users\\Victor\\"
                    "Documents\\POP-001.pdf"
                )
            )
        )

        self.assertEqual(
            resultado,
            "POP-001.pdf",
        )

    def test_normaliza_nome_linux(self):
        resultado = (
            ic.normalizar_nome_arquivo(
                "/tmp/documentos/POP-002.pdf"
            )
        )

        self.assertEqual(
            resultado,
            "POP-002.pdf",
        )

    def test_rejeita_nome_vazio(self):
        with self.assertRaises(
            ic.ErroImportacaoCorporativa
        ):
            ic.normalizar_nome_arquivo(
                "   "
            )

    def test_detecta_ocr(self):
        self.assertTrue(
            ic.texto_usou_ocr(
                (
                    "[Página 1]\n"
                    "[Extração: OCR]\n"
                    "Texto reconhecido"
                )
            )
        )

    def test_texto_normal_nao_marca_ocr(self):
        self.assertFalse(
            ic.texto_usou_ocr(
                "Texto extraído normalmente."
            )
        )

    def test_prepara_txt_real(self):
        dados = (
            "Procedimento de teste."
            .encode(
                "utf-8"
            )
        )

        previa = (
            ic.preparar_previa_versao(
                "POP-001.txt",
                dados,
            )
        )

        self.assertEqual(
            previa.nome_arquivo,
            "POP-001.txt",
        )

        self.assertEqual(
            previa.extensao,
            ".txt",
        )

        self.assertEqual(
            previa.texto_extraido,
            "Procedimento de teste.",
        )

        self.assertFalse(
            previa.usou_ocr
        )

    def test_prepara_arquivo_com_ocr(self):
        with patch.object(
            ic,
            "extrair_texto",
            return_value=(
                "[Extração: OCR]\n"
                "Texto reconhecido."
            ),
        ):
            previa = (
                ic.preparar_previa_versao(
                    "digitalizado.pdf",
                    b"pdf-ficticio",
                )
            )

        self.assertTrue(
            previa.usou_ocr
        )

        self.assertIn(
            "Texto reconhecido",
            previa.texto_extraido,
        )

    def test_rejeita_arquivo_vazio(self):
        with self.assertRaisesRegex(
            ic.ErroImportacaoCorporativa,
            "vazio",
        ):
            ic.preparar_previa_versao(
                "arquivo.txt",
                b"",
            )

    def test_rejeita_formato_invalido(self):
        with self.assertRaisesRegex(
            ic.ErroImportacaoCorporativa,
            "Formato",
        ):
            ic.preparar_previa_versao(
                "arquivo.exe",
                b"conteudo",
            )

    def test_converte_erro_do_extrator(self):
        from importacao import (
            ErroImportacao,
        )

        with patch.object(
            ic,
            "extrair_texto",
            side_effect=ErroImportacao(
                "PDF protegido não é aceito."
            ),
        ):
            with self.assertRaisesRegex(
                ic.ErroImportacaoCorporativa,
                "PDF protegido",
            ):
                ic.preparar_previa_versao(
                    "arquivo.pdf",
                    b"pdf",
                )


if __name__ == "__main__":
    unittest.main()