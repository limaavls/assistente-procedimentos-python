import unittest
from datetime import date, datetime, timedelta, timezone

import automacoes_corporativas as ac
import banco
import controle_acesso as ca
import governanca_documental as gd
from modelos import Empresa, RegistroAuditoria, TokenAutomacao

HOJE = date(2026, 12, 3)


class TestAutomacoes(unittest.TestCase):
    def setUp(self):
        self.engine = banco.criar_engine_banco("sqlite:///:memory:")
        banco.criar_tabelas(self.engine)
        self.fabrica = banco.criar_fabrica_sessoes(self.engine)
        self.ids = {}
        with banco.abrir_sessao(self.fabrica) as s:
            for sufixo in ("a", "b"):
                empresa = Empresa(nome=f"Empresa {sufixo}", slug=f"empresa-{sufixo}")
                s.add(empresa)
                s.flush()
                self.ids[f"empresa_{sufixo}"] = empresa.id
                for perfil in ("administrador", "colaborador"):
                    self.ids[f"{perfil}_{sufixo}"] = ca.criar_usuario(
                        s, empresa_id=empresa.id, nome=perfil, email=f"{perfil}@{sufixo}.com", perfil=perfil
                    ).id
                self.publicar(s, empresa.id, f"POP-{sufixo}-VENCIDO", date(2026, 11, 1))
                self.publicar(s, empresa.id, f"POP-{sufixo}-EM-DIA", date(2027, 1, 1))
                self.publicar(s, empresa.id, f"POP-{sufixo}-SEM-DATA", None)
            # rascunho vencido não conta
            documento = gd.criar_documento(s, empresa_id=self.ids["empresa_a"], codigo="POP-a-RASCUNHO", titulo="Rascunho")
            gd.criar_nova_versao(s, documento_id=documento.id, texto_extraido="Texto", data_revisao_prevista=date(2026, 1, 1))

    def tearDown(self):
        self.engine.dispose()

    def publicar(self, s, empresa_id, codigo, revisao):
        documento = gd.criar_documento(s, empresa_id=empresa_id, codigo=codigo, titulo=f"Título {codigo}")
        versao = gd.criar_nova_versao(
            s, documento_id=documento.id, texto_extraido="Texto interno do procedimento.",
            responsavel="Ana", data_revisao_prevista=revisao,
        )
        gd.publicar_versao(s, versao_id=versao.id, data_vigencia=date(2026, 1, 1))

    def emitir(self, empresa="a", escopos=frozenset({ac.ESCOPO_REVISOES}), **extra):
        with banco.abrir_sessao(self.fabrica) as s:
            registro, valor = ac.emitir_token(
                s, usuario_id=self.ids[f"administrador_{empresa}"], nome="n8n revisões", escopos=set(escopos), **extra
            )
            return registro.id, valor

    def listar(self, token):
        with banco.abrir_sessao(self.fabrica) as s:
            return ac.listar_revisoes_vencidas(s, token=token, hoje=HOJE)

    def test_lista_so_vencidas_vigentes_da_propria_empresa(self):
        _, token = self.emitir("a")
        itens = self.listar(token)
        self.assertEqual([i["codigo"] for i in itens], ["POP-a-VENCIDO"])
        self.assertEqual(itens[0]["data_revisao_prevista"], "2026-11-01")
        self.assertNotIn("Texto interno", str(itens))

    def test_token_de_outra_empresa_nao_ve_dados_da_primeira(self):
        _, token_b = self.emitir("b")
        self.assertEqual([i["codigo"] for i in self.listar(token_b)], ["POP-b-VENCIDO"])

    def test_registra_auditoria_sem_usuario(self):
        _, token = self.emitir("a")
        self.listar(token)
        with banco.abrir_sessao(self.fabrica) as s:
            evento = s.query(RegistroAuditoria).filter_by(evento="automacao_executada").one()
            self.assertEqual(evento.empresa_id, self.ids["empresa_a"])
            self.assertIsNone(evento.usuario_id)
            self.assertIn("1 item", evento.detalhes)

    def test_banco_guarda_so_o_hash(self):
        token_id, token = self.emitir("a")
        self.assertTrue(token.startswith("pop_"))
        with banco.abrir_sessao(self.fabrica) as s:
            registro = s.get(TokenAutomacao, token_id)
            self.assertNotEqual(registro.hash_sha256, token)
            self.assertNotIn(token, str(vars(registro)))

    def test_recusas(self):
        _, token = self.emitir("a")
        _, so_rascunho = self.emitir("a", escopos={ac.ESCOPO_RASCUNHOS})
        for invalido in ("", None, "abc", "pop_inexistente", token + "x", "pop_" + "a" * 300, so_rascunho):
            with self.subTest(token=str(invalido)[:20]):
                with self.assertRaises(ac.ErroAutomacao):
                    self.listar(invalido)

    def test_token_revogado_e_expirado(self):
        token_id, token = self.emitir("a")
        with banco.abrir_sessao(self.fabrica) as s:
            ac.revogar_token(s, usuario_id=self.ids["administrador_a"], token_id=token_id)
        with self.assertRaises(ac.ErroAutomacao):
            self.listar(token)
        token_id, token = self.emitir("a")
        with banco.abrir_sessao(self.fabrica) as s:
            s.get(TokenAutomacao, token_id).expira_em_utc = datetime.now(timezone.utc) - timedelta(seconds=1)
        with self.assertRaises(ac.ErroAutomacao):
            self.listar(token)

    def test_empresa_inativa_bloqueia_token(self):
        _, token = self.emitir("a")
        with banco.abrir_sessao(self.fabrica) as s:
            s.get(Empresa, self.ids["empresa_a"]).ativa = False
        with self.assertRaises(ac.ErroAutomacao):
            self.listar(token)

    def test_so_administrador_emite_e_revoga_na_propria_empresa(self):
        with banco.abrir_sessao(self.fabrica) as s:
            with self.assertRaises(ca.ErroAcesso):
                ac.emitir_token(s, usuario_id=self.ids["colaborador_a"], nome="x", escopos={ac.ESCOPO_REVISOES})
        token_id, token = self.emitir("a")
        with banco.abrir_sessao(self.fabrica) as s:
            with self.assertRaises(ca.ErroAcesso):
                ac.revogar_token(s, usuario_id=self.ids["administrador_b"], token_id=token_id)
        self.assertEqual(len(self.listar(token)), 1)

    def test_validacao_da_emissao(self):
        for extra in ({"escopos": set()}, {"escopos": {"tudo"}}, {"validade": timedelta(days=400)},
                      {"validade": timedelta(0)}):
            with self.subTest(extra=extra):
                with banco.abrir_sessao(self.fabrica) as s:
                    dados = {"escopos": {ac.ESCOPO_REVISOES}, **extra}
                    with self.assertRaises(ValueError):
                        ac.emitir_token(s, usuario_id=self.ids["administrador_a"], nome="n8n", **dados)

    def test_listar_tokens_so_da_propria_empresa_e_sem_segredos(self):
        token_id, token = self.emitir("a")
        self.emitir("b")
        with banco.abrir_sessao(self.fabrica) as s:
            ac.revogar_token(s, usuario_id=self.ids["administrador_a"], token_id=token_id)
            lista = ac.listar_tokens(s, usuario_id=self.ids["administrador_a"])
            self.assertEqual([(t["id"], t["ativo"]) for t in lista], [(token_id, False)])
            self.assertNotIn(token, str(lista))
            self.assertNotIn("hash", str(lista))
            with self.assertRaises(ca.ErroAcesso):
                ac.listar_tokens(s, usuario_id=self.ids["colaborador_a"])


if __name__ == "__main__":
    unittest.main()
