import unittest
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import api_automacoes as api
import automacoes_corporativas as ac
import banco
import controle_acesso as ca
import governanca_documental as gd
from modelos import Empresa, RegistroAuditoria


class TestApiAutomacoes(unittest.TestCase):
    def setUp(self):
        # StaticPool: o banco em memória precisa ser o mesmo entre threads do TestClient.
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        banco.criar_tabelas(self.engine)
        self.fabrica = banco.criar_fabrica_sessoes(self.engine)
        self.tokens = {}
        with banco.abrir_sessao(self.fabrica) as s:
            for sufixo in ("a", "b"):
                empresa = Empresa(nome=f"Empresa {sufixo}", slug=f"empresa-{sufixo}")
                s.add(empresa)
                s.flush()
                admin = ca.criar_usuario(s, empresa_id=empresa.id, nome="Admin", email=f"admin@{sufixo}.com",
                                         perfil="administrador")
                documento = gd.criar_documento(s, empresa_id=empresa.id, codigo=f"POP-{sufixo}", titulo="Título")
                versao = gd.criar_nova_versao(s, documento_id=documento.id, texto_extraido="Texto secreto.",
                                              responsavel="Ana", data_revisao_prevista=date(2026, 11, 1))
                gd.publicar_versao(s, versao_id=versao.id, data_vigencia=date(2026, 1, 1))
                _, self.tokens[sufixo] = ac.emitir_token(s, usuario_id=admin.id, nome="n8n",
                                                         escopos={ac.ESCOPO_REVISOES})
        api.app.dependency_overrides[api.obter_fabrica] = lambda: self.fabrica
        api.app.dependency_overrides[api.hoje_local] = lambda: date(2026, 12, 27)
        api.limitador = api.LimitadorChamadas(api.LIMITE_CHAMADAS, api.JANELA_SEGUNDOS)
        self.cliente = TestClient(api.app)

    def tearDown(self):
        api.app.dependency_overrides.clear()
        self.engine.dispose()

    def pedir(self, cabecalho=None):
        headers = {"Authorization": cabecalho} if cabecalho is not None else {}
        return self.cliente.get("/automacoes/revisoes-vencidas", headers=headers)

    def test_token_valido_lista_so_a_propria_empresa(self):
        resposta = self.pedir(f"Bearer {self.tokens['a']}")
        self.assertEqual(resposta.status_code, 200)
        corpo = resposta.json()
        self.assertEqual(corpo["quantidade"], 1)
        self.assertEqual(corpo["itens"][0]["codigo"], "POP-a")
        self.assertEqual(corpo["data_referencia"], "2026-12-27")
        self.assertNotIn("Texto secreto", resposta.text)

    def test_recusas_respondem_401_identico(self):
        for cabecalho in (None, "", "Bearer", "Basic abc", f"Token {self.tokens['a']}", "Bearer pop_invalido"):
            with self.subTest(cabecalho=cabecalho):
                resposta = self.pedir(cabecalho)
                self.assertEqual(resposta.status_code, 401)
                self.assertEqual(resposta.json(), {"detail": api.MENSAGEM_RECUSA})
                self.assertEqual(resposta.headers.get("www-authenticate"), "Bearer")

    def test_recusa_nao_grava_auditoria(self):
        self.pedir("Bearer pop_invalido")
        with banco.abrir_sessao(self.fabrica) as s:
            self.assertEqual(s.query(RegistroAuditoria).count(), 0)

    def test_sem_documentacao_publica(self):
        for caminho in ("/docs", "/redoc", "/openapi.json"):
            with self.subTest(caminho=caminho):
                self.assertEqual(self.cliente.get(caminho).status_code, 404)

    def test_metodo_nao_permitido(self):
        resposta = self.cliente.post("/automacoes/revisoes-vencidas",
                                     headers={"Authorization": f"Bearer {self.tokens['a']}"})
        self.assertEqual(resposta.status_code, 405)

    def test_limite_de_chamadas_por_token(self):
        relogio = [0.0]
        api.limitador = api.LimitadorChamadas(2, 60.0, relogio=lambda: relogio[0])
        cabecalho = f"Bearer {self.tokens['a']}"
        self.assertEqual([self.pedir(cabecalho).status_code for _ in range(3)], [200, 200, 429])
        resposta = self.pedir(cabecalho)
        self.assertEqual(resposta.headers.get("retry-after"), "60")
        # Outro token tem a própria cota.
        self.assertEqual(self.pedir(f"Bearer {self.tokens['b']}").status_code, 200)
        # Passada a janela, volta a responder.
        relogio[0] = 61.0
        self.assertEqual(self.pedir(cabecalho).status_code, 200)

    def test_chamada_limitada_nao_grava_auditoria(self):
        api.limitador = api.LimitadorChamadas(1, 60.0, relogio=lambda: 0.0)
        cabecalho = f"Bearer {self.tokens['a']}"
        self.pedir(cabecalho)
        self.pedir(cabecalho)
        with banco.abrir_sessao(self.fabrica) as s:
            self.assertEqual(s.query(RegistroAuditoria).count(), 1)


if __name__ == "__main__":
    unittest.main()
