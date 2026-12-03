import dataclasses
import io
import unittest

from PIL import Image

import banco
import controle_acesso as ca
from configuracoes_corporativas import ConfiguracaoCorporativa
from logotipos_corporativos import ErroLogotipo
from modelos import ConfiguracaoEmpresa, Empresa, LogotipoEmpresa, RegistroAuditoria
from persistencia_configuracoes_corporativas import (
    obter_configuracao,
    obter_logotipo,
    remover_logotipo,
    salvar_configuracao,
    salvar_logotipo,
)


def png(cor=(200, 0, 0, 255)) -> bytes:
    saida = io.BytesIO()
    Image.new("RGBA", (40, 20), cor).save(saida, format="PNG")
    return saida.getvalue()


class TestPersistenciaConfiguracoes(unittest.TestCase):
    def setUp(self):
        self.engine = banco.criar_engine_banco("sqlite:///:memory:")
        banco.criar_tabelas(self.engine)
        self.fabrica = banco.criar_fabrica_sessoes(self.engine)

        with banco.abrir_sessao(self.fabrica) as sessao:
            ids = {}
            for sufixo in ("a", "b"):
                empresa = Empresa(nome=f"Empresa {sufixo.upper()}", slug=f"empresa-{sufixo}")
                sessao.add(empresa)
                sessao.flush()
                ids[f"empresa_{sufixo}"] = empresa.id
                for perfil in ("administrador", "colaborador"):
                    usuario = ca.criar_usuario(
                        sessao,
                        empresa_id=empresa.id,
                        nome=f"{perfil} {sufixo}",
                        email=f"{perfil}@{sufixo}.com",
                        perfil=perfil,
                    )
                    ids[f"{perfil}_{sufixo}"] = usuario.id
        self.ids = ids

    def tearDown(self):
        self.engine.dispose()

    def config(self, empresa="a", **alteracoes):
        dados = {
            "empresa_id": self.ids[f"empresa_{empresa}"],
            "nome_comercial": "Marca A",
            "cor_primaria": "#112233",
        }
        dados.update(alteracoes)
        return ConfiguracaoCorporativa(**dados)

    def test_sem_registro_devolve_padrao_com_nome_da_empresa(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            configuracao = obter_configuracao(sessao, usuario_id=self.ids["colaborador_a"])
        self.assertEqual(configuracao.empresa_id, self.ids["empresa_a"])
        self.assertEqual(configuracao.nome_comercial, "Empresa A")

    def test_administrador_salva_e_colaborador_le(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            salvar_configuracao(
                sessao, usuario_id=self.ids["administrador_a"], configuracao=self.config()
            )
        with banco.abrir_sessao(self.fabrica) as sessao:
            lida = obter_configuracao(sessao, usuario_id=self.ids["colaborador_a"])
        self.assertEqual(lida, self.config())

    def test_salvar_de_novo_atualiza_a_mesma_linha(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            admin = self.ids["administrador_a"]
            salvar_configuracao(sessao, usuario_id=admin, configuracao=self.config())
            salvar_configuracao(
                sessao, usuario_id=admin, configuracao=self.config(nome_comercial="Marca Nova")
            )
            self.assertEqual(sessao.query(ConfiguracaoEmpresa).count(), 1)
            lida = obter_configuracao(sessao, usuario_id=admin)
        self.assertEqual(lida.nome_comercial, "Marca Nova")

    def test_salvar_registra_auditoria_com_campos_alterados(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            salvar_configuracao(
                sessao, usuario_id=self.ids["administrador_a"], configuracao=self.config()
            )
            registro = sessao.query(RegistroAuditoria).one()
        self.assertEqual(registro.evento, "configuracao_alterada")
        self.assertEqual(registro.empresa_id, self.ids["empresa_a"])
        self.assertEqual(registro.usuario_id, self.ids["administrador_a"])
        self.assertIn("nome_comercial", registro.detalhes)
        self.assertIn("cor_primaria", registro.detalhes)
        self.assertNotIn("Marca A", registro.detalhes)

    def test_salvar_sem_mudancas_nao_audita(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            admin = self.ids["administrador_a"]
            salvar_configuracao(sessao, usuario_id=admin, configuracao=self.config())
            salvar_configuracao(sessao, usuario_id=admin, configuracao=self.config())
            self.assertEqual(sessao.query(RegistroAuditoria).count(), 1)

    def test_colaborador_nao_pode_salvar(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            with self.assertRaises(ca.ErroAcesso):
                salvar_configuracao(
                    sessao, usuario_id=self.ids["colaborador_a"], configuracao=self.config()
                )
            self.assertEqual(sessao.query(ConfiguracaoEmpresa).count(), 0)

    def test_administrador_de_outra_empresa_nao_pode_salvar(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            with self.assertRaises(ca.ErroAcesso):
                salvar_configuracao(
                    sessao, usuario_id=self.ids["administrador_b"], configuracao=self.config("a")
                )
            self.assertEqual(sessao.query(ConfiguracaoEmpresa).count(), 0)
            self.assertEqual(sessao.query(RegistroAuditoria).count(), 0)

    def test_leitura_fica_restrita_a_empresa_do_usuario(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            salvar_configuracao(
                sessao, usuario_id=self.ids["administrador_a"], configuracao=self.config()
            )
        with banco.abrir_sessao(self.fabrica) as sessao:
            lida_b = obter_configuracao(sessao, usuario_id=self.ids["colaborador_b"])
        self.assertEqual(lida_b.empresa_id, self.ids["empresa_b"])
        self.assertEqual(lida_b.nome_comercial, "Empresa B")

    def test_usuario_inativo_e_bloqueado(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            ca.desativar_usuario(sessao, usuario_id=self.ids["administrador_a"])
            with self.assertRaises(ca.ErroAcesso):
                obter_configuracao(sessao, usuario_id=self.ids["administrador_a"])
            with self.assertRaises(ca.ErroAcesso):
                salvar_configuracao(
                    sessao, usuario_id=self.ids["administrador_a"], configuracao=self.config()
                )

    def test_empresa_inativa_e_bloqueada(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            sessao.get(Empresa, self.ids["empresa_a"]).ativa = False
            with self.assertRaises(ca.ErroAcesso):
                obter_configuracao(sessao, usuario_id=self.ids["colaborador_a"])

    def test_usuario_inexistente_e_bloqueado(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            with self.assertRaises(ca.ErroAcesso):
                obter_configuracao(sessao, usuario_id="nao-existe")

    def test_rejeita_objeto_que_nao_e_configuracao(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            with self.assertRaises(TypeError):
                salvar_configuracao(
                    sessao,
                    usuario_id=self.ids["administrador_a"],
                    configuracao=dataclasses.asdict(self.config()),
                )

    def test_excluir_empresa_remove_configuracao(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            salvar_configuracao(
                sessao, usuario_id=self.ids["administrador_a"], configuracao=self.config()
            )
        with banco.abrir_sessao(self.fabrica) as sessao:
            sessao.delete(sessao.get(Empresa, self.ids["empresa_a"]))
        with banco.abrir_sessao(self.fabrica) as sessao:
            self.assertEqual(sessao.query(ConfiguracaoEmpresa).count(), 0)

    def test_logotipo_salvo_pelo_admin_e_lido_pelo_colaborador(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            self.assertIsNone(obter_logotipo(sessao, usuario_id=self.ids["colaborador_a"]))
            salvar_logotipo(sessao, usuario_id=self.ids["administrador_a"], dados=png())
        with banco.abrir_sessao(self.fabrica) as sessao:
            conteudo = obter_logotipo(sessao, usuario_id=self.ids["colaborador_a"])
            self.assertEqual(conteudo[1:4], b"PNG")
            self.assertIsNone(obter_logotipo(sessao, usuario_id=self.ids["colaborador_b"]))
            self.assertEqual(sessao.query(RegistroAuditoria).count(), 1)

    def test_logotipo_igual_nao_duplica_auditoria(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            admin = self.ids["administrador_a"]
            salvar_logotipo(sessao, usuario_id=admin, dados=png())
            salvar_logotipo(sessao, usuario_id=admin, dados=png())
            salvar_logotipo(sessao, usuario_id=admin, dados=png((0, 0, 200, 255)))
            self.assertEqual(sessao.query(LogotipoEmpresa).count(), 1)
            self.assertEqual(sessao.query(RegistroAuditoria).count(), 2)

    def test_colaborador_nao_salva_nem_remove_logotipo(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            salvar_logotipo(sessao, usuario_id=self.ids["administrador_a"], dados=png())
            for funcao, extra in ((salvar_logotipo, {"dados": png()}), (remover_logotipo, {})):
                with self.subTest(funcao=funcao.__name__):
                    with self.assertRaises(ca.ErroAcesso):
                        funcao(sessao, usuario_id=self.ids["colaborador_a"], **extra)
            self.assertEqual(sessao.query(LogotipoEmpresa).count(), 1)

    def test_admin_de_outra_empresa_nao_afeta_logotipo(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            salvar_logotipo(sessao, usuario_id=self.ids["administrador_a"], dados=png())
            remover_logotipo(sessao, usuario_id=self.ids["administrador_b"])
            self.assertIsNotNone(obter_logotipo(sessao, usuario_id=self.ids["colaborador_a"]))

    def test_logotipo_invalido_nao_grava_nada(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            with self.assertRaises(ErroLogotipo):
                salvar_logotipo(sessao, usuario_id=self.ids["administrador_a"], dados=b"<svg/>")
            self.assertEqual(sessao.query(LogotipoEmpresa).count(), 0)
            self.assertEqual(sessao.query(RegistroAuditoria).count(), 0)

    def test_remover_logotipo(self):
        with banco.abrir_sessao(self.fabrica) as sessao:
            admin = self.ids["administrador_a"]
            salvar_logotipo(sessao, usuario_id=admin, dados=png())
            remover_logotipo(sessao, usuario_id=admin)
            remover_logotipo(sessao, usuario_id=admin)
            self.assertIsNone(obter_logotipo(sessao, usuario_id=admin))
            self.assertEqual(sessao.query(RegistroAuditoria).count(), 2)


if __name__ == "__main__":
    unittest.main()
