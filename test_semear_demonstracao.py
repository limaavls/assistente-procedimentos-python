import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import banco
import semear_demonstracao as sd
from busca_corporativa import buscar_documentos_corporativos
from modelos import ConfiguracaoEmpresa, Documento, Empresa, LogotipoEmpresa, Usuario
from validacao_documental_segura import validar_texto_documental

ADMIN = "admin@exemplo.com"


def _png() -> bytes:
    saida = io.BytesIO()
    Image.new("RGBA", (20, 20), (254, 233, 20, 255)).save(saida, format="PNG")
    return saida.getvalue()


class TestSemearDemonstracao(unittest.TestCase):
    def setUp(self):
        self.engine = banco.criar_engine_banco("sqlite:///:memory:")
        banco.criar_tabelas(self.engine)
        self.fabrica = banco.criar_fabrica_sessoes(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def semear(self, **extra):
        with banco.abrir_sessao(self.fabrica) as sessao:
            return sd.semear(sessao, admin_email=ADMIN, **extra)

    def usuario(self, sessao, email):
        return sessao.query(Usuario).filter_by(email=email).one()

    def codigos_encontrados(self, sessao, email, pergunta):
        resultado = buscar_documentos_corporativos(
            sessao, usuario_id=self.usuario(sessao, email).id, pergunta=pergunta, modo="palavras"
        )
        return {fonte.codigo for fonte in resultado.fontes.values()}

    def test_cria_estrutura_completa(self):
        self.semear(logo=_png())
        with banco.abrir_sessao(self.fabrica) as sessao:
            empresa = sessao.query(Empresa).filter_by(slug=sd.SLUG).one()
            self.assertEqual(len(empresa.areas), len(sd.AREAS))
            self.assertEqual(len(empresa.usuarios), 1 + len(sd.USUARIOS_FICTICIOS))
            self.assertEqual(self.usuario(sessao, ADMIN).perfil, "administrador")
            self.assertEqual(sessao.query(Documento).count(), len(sd.DOCUMENTOS))
            self.assertEqual(sessao.get(ConfiguracaoEmpresa, empresa.id).cor_primaria, "#FEE914")
            self.assertIsNotNone(sessao.get(LogotipoEmpresa, empresa.id))

    def test_rodar_de_novo_nao_duplica(self):
        self.semear()
        relatorio = self.semear()
        self.assertIn("empresa já existia: Panda Solutions", relatorio)
        self.assertFalse(any(linha.startswith(("área criada", "usuário criado", "documento publicado"))
                             for linha in relatorio))
        with banco.abrir_sessao(self.fabrica) as sessao:
            self.assertEqual(sessao.query(Documento).count(), len(sd.DOCUMENTOS))

    def test_controle_de_acesso_por_area(self):
        self.semear()
        with banco.abrir_sessao(self.fabrica) as sessao:
            colaboradora = "colaboradora@panda-demo.invalid"
            # Almoxarifado é a área dela; RH não é.
            self.assertIn("POP-ALM-001", self.codigos_encontrados(sessao, colaboradora, "recebimento de materiais nota fiscal"))
            self.assertNotIn("POP-RH-002", self.codigos_encontrados(sessao, colaboradora, "solicitação de férias antecedência"))
            # Documento geral (TI) é visível a todos.
            self.assertIn("POP-TI-003", self.codigos_encontrados(sessao, colaboradora, "chamado de suporte prioridade"))
            # O administrador vê tudo da própria empresa.
            self.assertIn("POP-RH-002", self.codigos_encontrados(sessao, ADMIN, "solicitação de férias antecedência"))

    def test_pops_passam_na_validacao_documental(self):
        for item in sd.DOCUMENTOS:
            with self.subTest(arquivo=item.arquivo):
                texto = (sd.PASTA_POPS / item.arquivo).read_text(encoding="utf-8")
                self.assertTrue(texto.startswith("DOCUMENTO FICTÍCIO"))
                self.assertTrue(validar_texto_documental(texto).seguro)

    def test_admin_existente_sem_perfil_admin_e_recusado(self):
        self.semear()
        with banco.abrir_sessao(self.fabrica) as sessao:
            with self.assertRaises(ValueError):
                sd.semear(sessao, admin_email="colaboradora@panda-demo.invalid")


class TestLinhaDeComando(unittest.TestCase):
    def test_outro_banco_sem_executar_so_simula(self):
        with patch.object(sd.banco, "criar_engine_banco") as criar:
            with redirect_stdout(io.StringIO()) as saida:
                codigo = sd.main(["--admin-email", ADMIN, "--banco", "postgresql://u:p@h/db"])
        self.assertEqual(codigo, 0)
        criar.assert_not_called()
        self.assertIn("Simulação", saida.getvalue())

    def test_padrao_grava_no_sqlite_da_demonstracao(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
            destino = Path(pasta) / "demo.db"
            with patch.object(sd, "BANCO_DEMONSTRACAO", destino), redirect_stdout(io.StringIO()):
                self.assertEqual(sd.main(["--admin-email", ADMIN]), 0)
            self.assertTrue(destino.exists())


if __name__ == "__main__":
    unittest.main()
