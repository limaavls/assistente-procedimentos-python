import unittest

import banco
import busca_corporativa as bc
import controle_acesso as ca
import governanca_documental as gd

from modelos import Empresa


class TestBuscaCorporativa(
    unittest.TestCase
):

    def setUp(self):
        self.engine = (
            banco.criar_engine_banco(
                "sqlite:///:memory:"
            )
        )

        banco.criar_tabelas(
            self.engine
        )

        self.fabrica = (
            banco.criar_fabrica_sessoes(
                self.engine
            )
        )

    def tearDown(self):
        self.engine.dispose()

    def criar_empresa(
        self,
        *,
        nome="Empresa Teste",
        slug="empresa-teste",
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            empresa = Empresa(
                nome=nome,
                slug=slug,
            )

            sessao.add(
                empresa
            )

            sessao.flush()

            empresa_id = (
                empresa.id
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            return sessao.get(
                Empresa,
                empresa_id,
            )

    def criar_documento_publicado(
        self,
        sessao,
        *,
        empresa_id,
        codigo,
        titulo,
        texto,
        area_id=None,
    ):
        documento = (
            gd.criar_documento(
                sessao,
                empresa_id=empresa_id,
                area_id=area_id,
                codigo=codigo,
                titulo=titulo,
                tipo="POP",
            )
        )

        versao = (
            gd.criar_nova_versao(
                sessao,
                documento_id=(
                    documento.id
                ),
                texto_extraido=texto,
            )
        )

        gd.publicar_versao(
            sessao,
            versao_id=versao.id,
        )

        return documento

    def test_rejeita_modo_invalido(
        self,
    ):
        self.assertRaises(
            bc.ErroBuscaCorporativa,
            bc.validar_modo,
            "qualquer",
        )

    def test_rejeita_pergunta_vazia(
        self,
    ):
        self.assertRaises(
            bc.ErroBuscaCorporativa,
            bc.validar_pergunta,
            "   ",
        )

    def test_admin_busca_documento_da_empresa(
        self,
    ):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            self.criar_documento_publicado(
                sessao,
                empresa_id=empresa.id,
                codigo="POP-001",
                titulo="Higienização",
                texto=(
                    "A higienização deve ser realizada "
                    "com água e detergente aprovado."
                ),
            )

            admin = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Admin",
                email="admin@empresa.com",
                perfil="administrador",
            )

            usuario_id = admin.id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            resultado = (
                bc.buscar_documentos_corporativos(
                    sessao,
                    usuario_id=usuario_id,
                    pergunta="Como fazer higienização?",
                    modo="palavras",
                )
            )

            self.assertEqual(
                resultado.modo,
                "palavras",
            )

            self.assertGreater(
                len(
                    resultado.resultados_busca
                ),
                0,
            )

            metadados = (
                bc.metadados_do_resultado(
                    resultado
                )
            )

            self.assertEqual(
                metadados[
                    0
                ].codigo,
                "POP-001",
            )

    def test_colaborador_nao_busca_area_sem_permissao(
        self,
    ):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            qualidade = gd.criar_area(
                sessao,
                empresa_id=empresa.id,
                nome="Qualidade",
            )

            producao = gd.criar_area(
                sessao,
                empresa_id=empresa.id,
                nome="Produção",
            )

            self.criar_documento_publicado(
                sessao,
                empresa_id=empresa.id,
                area_id=qualidade.id,
                codigo="POP-QUAL",
                titulo="Qualidade",
                texto=(
                    "Auditoria interna da qualidade."
                ),
            )

            self.criar_documento_publicado(
                sessao,
                empresa_id=empresa.id,
                area_id=producao.id,
                codigo="POP-PROD",
                titulo="Produção",
                texto=(
                    "Procedimento exclusivo "
                    "de produção da linha."
                ),
            )

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Maria",
                email="maria@empresa.com",
            )

            ca.vincular_usuario_area(
                sessao,
                usuario_id=usuario.id,
                area_id=qualidade.id,
            )

            usuario_id = usuario.id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            resultado = (
                bc.buscar_documentos_corporativos(
                    sessao,
                    usuario_id=usuario_id,
                    pergunta=(
                        "procedimento exclusivo "
                        "de produção"
                    ),
                    modo="palavras",
                )
            )

            metadados = (
                bc.metadados_do_resultado(
                    resultado
                )
            )

            codigos = {
                item.codigo
                for item in metadados
            }

            self.assertNotIn(
                "POP-PROD",
                codigos,
            )

    def test_usuario_de_outra_empresa_nao_recupera_documento(
        self,
    ):
        empresa_1 = (
            self.criar_empresa(
                nome="Empresa Um",
                slug="empresa-um",
            )
        )

        empresa_2 = (
            self.criar_empresa(
                nome="Empresa Dois",
                slug="empresa-dois",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            self.criar_documento_publicado(
                sessao,
                empresa_id=empresa_2.id,
                codigo="EXCLUSIVO-001",
                titulo=(
                    "Procedimento Exclusivo"
                ),
                texto=(
                    "A etapa operacional exclusiva "
                    "da empresa dois utiliza o processo "
                    "interno Alfa Sete."
                ),
            )

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa_1.id,
                nome="Admin",
                email="admin@empresa1.com",
                perfil="administrador",
            )

            usuario_id = usuario.id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            resultado = (
                bc.buscar_documentos_corporativos(
                    sessao,
                    usuario_id=usuario_id,
                    pergunta=(
                        "processo interno Alfa Sete"
                    ),
                    modo="palavras",
                )
            )

            self.assertEqual(
                resultado.resultados_busca,
                (),
            )

            self.assertEqual(
                resultado.fontes,
                {},
            )

    def test_rascunho_nao_entra_na_busca(
        self,
    ):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documento = (
                gd.criar_documento(
                    sessao,
                    empresa_id=empresa.id,
                    codigo="POP-RASC",
                    titulo="Rascunho",
                )
            )

            gd.criar_nova_versao(
                sessao,
                documento_id=documento.id,
                texto_extraido=(
                    "Texto que não pode ser buscado."
                ),
            )

            admin = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Admin",
                email="admin@empresa.com",
                perfil="administrador",
            )

            usuario_id = admin.id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            resultado = (
                bc.buscar_documentos_corporativos(
                    sessao,
                    usuario_id=usuario_id,
                    pergunta="não pode ser buscado",
                    modo="palavras",
                )
            )

            self.assertEqual(
                resultado.resultados_busca,
                (),
            )

    def test_tres_modos_sao_aceitos(
        self,
    ):
        for modo in (
            "palavras",
            "semantica",
            "hibrida",
        ):
            with self.subTest(
                modo=modo
            ):
                self.assertEqual(
                    bc.validar_modo(
                        modo
                    ),
                    modo,
                )

    def test_sem_documentos_permitidos_retorna_vazio(
        self,
    ):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Usuário",
                email="usuario@empresa.com",
            )

            usuario_id = usuario.id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            resultado = (
                bc.buscar_documentos_corporativos(
                    sessao,
                    usuario_id=usuario_id,
                    pergunta="qualquer pergunta",
                    modo="palavras",
                )
            )

            self.assertEqual(
                resultado.resultados_busca,
                (),
            )

            self.assertEqual(
                resultado.fontes,
                {},
            )


if __name__ == "__main__":
    unittest.main()