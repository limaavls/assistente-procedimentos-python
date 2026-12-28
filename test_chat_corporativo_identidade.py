import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

import banco
import chat_corporativo as cc
import controle_acesso as ca
from configuracoes_corporativas import ConfiguracaoCorporativa
from modelos import Empresa
from persistencia_configuracoes_corporativas import salvar_configuracao, salvar_logotipo


def _chat_logado(database_url: str, email: str, historico: list | None = None, contexto=None) -> None:
    """Executa o main() do chat com login simulado e banco temporário."""
    from unittest.mock import patch

    import streamlit as st

    import banco
    import chat_corporativo as cc

    if historico is not None and "corp_historico" not in st.session_state:
        st.session_state["corp_historico"] = historico
        # Mesmo contexto: o chat não limpa a conversa ao abrir.
        st.session_state["corp_contexto_conversa"] = contexto

    fabrica = banco.criar_fabrica_sessoes(banco.criar_engine_banco(database_url))
    usuario = {"is_logged_in": True}  # st.user é um mapeamento
    with patch.object(cc, "obter_fabrica", return_value=fabrica), \
            patch.object(cc.st, "user", usuario), \
            patch.object(cc, "claims_do_streamlit", return_value={"email": email, "sub": "1"}):
        cc.main()


def _png() -> bytes:
    saida = io.BytesIO()
    Image.new("RGBA", (40, 40), (254, 233, 20, 255)).save(saida, format="PNG")
    return saida.getvalue()


TURNO = {
    "pergunta": "Pergunta {n}",
    "resposta": {
        "status": "respondida",
        "mensagem_principal": "Resposta {n}",
        "linhas_itens": [],
        "fontes": [{
            "identificador": "F1", "codigo": "POP-1", "titulo": "Recebimento", "versao": 1,
            "tipo": None, "area": None, "data_vigencia": None, "localizacao": None,
            "trecho": "Trecho", "citacoes": [],
        }],
    },
}


def turnos(quantidade: int) -> list:
    return [
        {"pergunta": f"Pergunta {n}", "resposta": {**TURNO["resposta"], "mensagem_principal": f"Resposta {n}"}}
        for n in range(1, quantidade + 1)
    ]


class TestChatIdentidade(unittest.TestCase):
    def setUp(self):
        # O engine criado dentro da AppTest segura o arquivo no Windows.
        self.pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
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

    def personalizar(self, **campos):
        with banco.abrir_sessao(self.fabrica) as sessao:
            salvar_configuracao(
                sessao,
                usuario_id=self.admin,
                configuracao=ConfiguracaoCorporativa(
                    empresa_id=self.empresa_id,
                    nome_comercial="Panda Solutions",
                    nome_assistente="Panda Assistente",
                    cor_primaria="#FEE914",
                    cor_secundaria="#09080F",
                    cor_destaque="#01DFFD",
                    mensagem_boas_vindas="Bem-vindo à Panda!",
                    **campos,
                ),
            )
            salvar_logotipo(sessao, usuario_id=self.admin, dados=_png())

    def abrir(self, email="bia@panda.com", historico=None) -> AppTest:
        usuario_id = self.admin if email.startswith("ana") else self.colaborador
        tela = AppTest.from_function(
            _chat_logado,
            args=(self.url, email, historico, (self.empresa_id, usuario_id)),
            default_timeout=30,
        )
        tela.run()
        self.assertEqual([str(e.value) for e in tela.exception], [])
        return tela

    def test_carregar_identidade_padrao_e_falha_segura(self):
        configuracao, logotipo = cc.carregar_identidade(self.fabrica, self.admin)
        self.assertEqual(configuracao.nome_comercial, "Panda Solutions")
        self.assertIsNone(logotipo)
        with self.assertLogs(cc.LOGGER, "WARNING"):
            self.assertIsNone(cc.carregar_identidade(self.fabrica, "nao-existe"))

    def test_empresas_com_mesmo_nome_podem_ser_escolhidas(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            outra = Empresa(nome="Panda Solutions", slug="panda-filial")
            sessao.add(outra)
            sessao.flush()
            outra_id = outra.id
            ca.criar_usuario(sessao, empresa_id=outra.id, nome="Bia", email="bia@panda.com")
        tela = self.abrir()
        seletor = tela.selectbox(key="corp_empresa_autenticada")
        self.assertEqual(
            sorted(seletor.options),
            ["Panda Solutions (panda)", "Panda Solutions (panda-filial)"],
        )
        escolhidas = set()
        for opcao in seletor.options:
            tela.selectbox(key="corp_empresa_autenticada").select(opcao).run()
            self.assertEqual([str(e.value) for e in tela.exception], [])
            escolhidas.add(tela.session_state["corp_contexto_conversa"][0])
        self.assertEqual(escolhidas, {self.empresa_id, outra_id})

    def test_chat_aplica_identidade_da_empresa(self):
        self.personalizar(descricao="Base oficial de POPs")
        tela = self.abrir()
        self.assertEqual(tela.title[0].value, "Panda Assistente")
        self.assertIn("Base oficial de POPs", [c.value for c in tela.caption])
        self.assertTrue(any("--marca-fundo:#09080F" in m.value for m in tela.markdown))
        self.assertTrue(any("Bem\\-vindo à Panda\\!" == m.value for m in tela.markdown))
        # O aviso de segurança continua fixo.
        self.assertTrue(any("documentos vigentes" in c.value for c in tela.caption))

    def test_colaborador_nao_ve_personalizacao_e_admin_ve(self):
        self.assertNotIn("Personalização", [e.label for e in self.abrir().expander])
        self.assertIn("Personalização", [e.label for e in self.abrir("ana@panda.com").expander])

    def test_preferencias_de_exibicao(self):
        self.personalizar(fontes_expandidas=True, historico_expandido=False)
        tela = self.abrir(historico=turnos(3))

        def fontes():
            return [e for e in tela.expander if e.label.startswith("POP-1")]

        self.assertFalse(tela.toggle[0].value)
        self.assertEqual(len(fontes()), 1)  # só a última resposta
        self.assertTrue(all(e.proto.expanded for e in fontes()))

        tela.toggle[0].set_value(True).run()
        self.assertEqual([str(e.value) for e in tela.exception], [])
        self.assertEqual(len(fontes()), 3)  # nada foi removido

    def test_sem_personalizacao_mostra_tudo_como_antes(self):
        tela = self.abrir(historico=turnos(2))
        self.assertTrue(tela.toggle[0].value)
        self.assertEqual(len([e for e in tela.expander if e.label.startswith("POP-1")]), 2)

    def test_campo_de_pergunta_continua_na_tela_com_pergunta_pendente(self):
        # Sem o campo fixo, o Streamlit volta a página para o topo.
        tela = self.abrir()
        self.assertFalse(tela.chat_input[0].disabled)

        tela.chat_input[0].set_value("Como pedir férias?").run()

        self.assertEqual([str(e.value) for e in tela.exception], [])
        self.assertEqual(tela.session_state["corp_pendente"]["pergunta"], "Como pedir férias?")
        self.assertTrue(tela.chat_input[0].disabled)

        tela.button(key="corp_cancelar").click().run()
        self.assertFalse(tela.chat_input[0].disabled)

    def test_modelo_e_preparado_uma_vez_ao_escolher_busca_com_significado(self):
        cc.preparar_busca_semantica.clear()
        self.addCleanup(cc.preparar_busca_semantica.clear)
        with patch.object(cc, "obter_indice") as obter:
            tela = self.abrir()
            obter.assert_not_called()  # por palavras não usa o modelo

            tela.selectbox(key="corp_modo").set_value(cc.MODO_HIBRIDO).run()
            tela.run()
            cc.preparar_busca_semantica().join(5)

        obter.assert_called_once_with()

    def test_falha_ao_preparar_modelo_nao_derruba_o_chat(self):
        cc.preparar_busca_semantica.clear()
        self.addCleanup(cc.preparar_busca_semantica.clear)
        with patch.object(cc, "obter_indice", side_effect=OSError("sem modelo")), \
                self.assertLogs(cc.LOGGER, "WARNING"):
            cc.preparar_busca_semantica().join(5)


if __name__ == "__main__":
    unittest.main()
