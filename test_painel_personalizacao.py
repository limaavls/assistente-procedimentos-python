import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

import banco
import controle_acesso as ca
from modelos import ConfiguracaoEmpresa, Empresa, TokenAutomacao


def _tela(database_url: str, usuario_id: str) -> None:
    import banco
    from painel_personalizacao import renderizar_personalizacao

    engine = banco.criar_engine_banco(database_url)
    renderizar_personalizacao(banco.criar_fabrica_sessoes(engine), usuario_id)


def _tela_tokens(database_url: str, usuario_id: str) -> None:
    import banco
    from painel_personalizacao import renderizar_tokens_automacao

    engine = banco.criar_engine_banco(database_url)
    renderizar_tokens_automacao(banco.criar_fabrica_sessoes(engine), usuario_id)


class TestPainelPersonalizacao(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # o engine da AppTest segura o arquivo no Windows
        self.url = f"sqlite:///{Path(self.pasta.name) / 'teste.db'}"
        self.engine = banco.criar_engine_banco(self.url)
        banco.criar_tabelas(self.engine)
        self.fabrica = banco.criar_fabrica_sessoes(self.engine)
        with banco.abrir_sessao(self.fabrica) as sessao:
            empresa = Empresa(nome="Panda Solutions", slug="panda")
            sessao.add(empresa)
            sessao.flush()
            self.empresa_id = empresa.id
            self.admin = ca.criar_usuario(
                sessao, empresa_id=empresa.id, nome="Ana", email="ana@panda.com", perfil="administrador"
            ).id
            self.colaborador = ca.criar_usuario(
                sessao, empresa_id=empresa.id, nome="Bia", email="bia@panda.com"
            ).id

    def tearDown(self):
        self.engine.dispose()
        self.pasta.cleanup()

    def abrir(self, usuario_id: str) -> AppTest:
        tela = AppTest.from_function(_tela, args=(self.url, usuario_id), default_timeout=30)
        tela.run()
        self.assertEqual([str(e.value) for e in tela.exception], [])
        return tela

    def salvar_nome(self, tela: AppTest, nome: str) -> AppTest:
        tela.text_input[0].set_value(nome)
        [b for b in tela.button if b.label == "Salvar identidade"][0].click().run()
        return tela

    def configuracao_gravada(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            registro = sessao.get(ConfiguracaoEmpresa, self.empresa_id)
            return None if registro is None else registro.nome_comercial

    def test_administrador_ve_valores_atuais_e_salva(self):
        tela = self.abrir(self.admin)
        self.assertEqual(tela.text_input[0].value, "Panda Solutions")
        self.salvar_nome(tela, "Panda Solutions Ltda")
        self.assertEqual([s.value for s in tela.success], ["Identidade salva."])
        self.assertEqual(self.configuracao_gravada(), "Panda Solutions Ltda")

    def test_colaborador_nao_consegue_salvar(self):
        tela = self.salvar_nome(self.abrir(self.colaborador), "Invasor")
        self.assertEqual([e.value for e in tela.error], ["Acesso não autorizado."])
        self.assertIsNone(self.configuracao_gravada())

    def test_valor_invalido_mostra_erro_e_nao_grava(self):
        tela = self.salvar_nome(self.abrir(self.admin), "   ")
        self.assertEqual([e.value for e in tela.error], ["nome_comercial é obrigatório."])
        self.assertIsNone(self.configuracao_gravada())

    def test_usuario_desconhecido_nao_ve_formulario(self):
        tela = self.abrir("nao-existe")
        self.assertEqual([e.value for e in tela.error], ["Acesso não autorizado."])
        self.assertEqual(len(tela.text_input), 0)


    def abrir_tokens(self, usuario_id):
        tela = AppTest.from_function(_tela_tokens, args=(self.url, usuario_id), default_timeout=30)
        tela.run()
        self.assertEqual([str(e.value) for e in tela.exception], [])
        return tela

    def tokens_gravados(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            return sessao.query(TokenAutomacao).all()

    def test_admin_emite_token_visto_uma_vez_e_revoga(self):
        tela = self.abrir_tokens(self.admin)
        tela.text_input[0].set_value("n8n revisões")
        [b for b in tela.button if b.label == "Emitir token"][0].click().run()
        self.assertEqual([str(e.value) for e in tela.exception], [])
        self.assertEqual(len(tela.code), 1)
        self.assertTrue(tela.code[0].value.startswith("pop_"))
        self.assertEqual(len(self.tokens_gravados()), 1)
        [b for b in tela.button if b.label == "Já copiei"][0].click().run()
        self.assertEqual(len(tela.code), 0)
        [b for b in tela.button if b.label == "Revogar"][0].click().run()
        self.assertIn("Token revogado.", [x.value for x in tela.success])
        self.assertIsNotNone(self.tokens_gravados()[0].revogado_em_utc)

    def test_colaborador_nao_ve_nem_emite_tokens(self):
        tela = self.abrir_tokens(self.colaborador)
        self.assertEqual([e.value for e in tela.error], ["Acesso não autorizado."])
        self.assertEqual(len(tela.text_input), 0)
        self.assertEqual(self.tokens_gravados(), [])


if __name__ == "__main__":
    unittest.main()
