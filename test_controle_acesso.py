import unittest

from sqlalchemy.exc import IntegrityError

import banco
import controle_acesso as ca
import governanca_documental as gd
from modelos import (
    Empresa,
)


class TestControleAcesso(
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

    def criar_empresa(
        self,
        *,
        nome="Empresa Teste",
        slug="empresa-teste",
        ativa=True,
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            empresa = Empresa(
                nome=nome,
                slug=slug,
                ativa=ativa,
            )

            sessao.add(
                empresa
            )

        return empresa

    def test_cria_usuario(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Victor",
                email="VICTOR@EXEMPLO.COM",
                perfil="administrador",
            )

            self.assertEqual(
                usuario.email,
                "victor@exemplo.com",
            )

            self.assertEqual(
                usuario.perfil,
                "administrador",
            )

    def test_rejeita_perfil_invalido(self):
        empresa = (
            self.criar_empresa()
        )

        with self.assertRaisesRegex(
            ca.ErroAcesso,
            "Perfil",
        ):
            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                ca.criar_usuario(
                    sessao,
                    empresa_id=empresa.id,
                    nome="Teste",
                    email="teste@empresa.com",
                    perfil="superusuario",
                )

    def test_email_unico_por_empresa(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Um",
                email="usuario@empresa.com",
            )

        with self.assertRaisesRegex(
            ca.ErroAcesso,
            "Já existe",
        ):
            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                ca.criar_usuario(
                    sessao,
                    empresa_id=empresa.id,
                    nome="Dois",
                    email="USUARIO@EMPRESA.COM",
                )

    def test_mesmo_email_pode_existir_em_empresas_diferentes(self):
        empresa_1 = (
            self.criar_empresa(
                nome="Empresa 1",
                slug="empresa-1",
            )
        )

        empresa_2 = (
            self.criar_empresa(
                nome="Empresa 2",
                slug="empresa-2",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            usuario_1 = ca.criar_usuario(
                sessao,
                empresa_id=empresa_1.id,
                nome="Victor 1",
                email="victor@exemplo.com",
            )

            usuario_2 = ca.criar_usuario(
                sessao,
                empresa_id=empresa_2.id,
                nome="Victor 2",
                email="victor@exemplo.com",
            )

            self.assertNotEqual(
                usuario_1.id,
                usuario_2.id,
            )

    def test_vincula_usuario_a_area(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            area = gd.criar_area(
                sessao,
                empresa_id=empresa.id,
                nome="Qualidade",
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
                area_id=area.id,
            )

            self.assertEqual(
                len(
                    usuario.areas
                ),
                1,
            )

            self.assertEqual(
                usuario.areas[
                    0
                ].nome,
                "Qualidade",
            )

    def test_nao_vincula_area_de_outra_empresa(self):
        empresa_1 = (
            self.criar_empresa(
                nome="Empresa 1",
                slug="empresa-1",
            )
        )

        empresa_2 = (
            self.criar_empresa(
                nome="Empresa 2",
                slug="empresa-2",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa_1.id,
                nome="João",
                email="joao@empresa1.com",
            )

            area = gd.criar_area(
                sessao,
                empresa_id=empresa_2.id,
                nome="Produção",
            )

            usuario_id = (
                usuario.id
            )

            area_id = (
                area.id
            )

        with self.assertRaisesRegex(
            ca.ErroAcesso,
            "empresas diferentes",
        ):
            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                ca.vincular_usuario_area(
                    sessao,
                    usuario_id=(
                        usuario_id
                    ),
                    area_id=area_id,
                )

    def test_admin_acessa_todos_documentos_da_empresa(self):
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

            gd.criar_documento(
                sessao,
                empresa_id=empresa.id,
                area_id=qualidade.id,
                codigo="POP-001",
                titulo="Qualidade",
            )

            gd.criar_documento(
                sessao,
                empresa_id=empresa.id,
                area_id=producao.id,
                codigo="POP-002",
                titulo="Produção",
            )

            admin = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Admin",
                email="admin@empresa.com",
                perfil="administrador",
            )

            admin_id = (
                admin.id
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documentos = (
                ca.listar_documentos_permitidos(
                    sessao,
                    usuario_id=admin_id,
                )
            )

            self.assertEqual(
                len(
                    documentos
                ),
                2,
            )

    def test_colaborador_acessa_somente_area_vinculada(self):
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

            gd.criar_documento(
                sessao,
                empresa_id=empresa.id,
                area_id=qualidade.id,
                codigo="POP-001",
                titulo="Qualidade",
            )

            gd.criar_documento(
                sessao,
                empresa_id=empresa.id,
                area_id=producao.id,
                codigo="POP-002",
                titulo="Produção",
            )

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Maria",
                email="maria@empresa.com",
                perfil="colaborador",
            )

            ca.vincular_usuario_area(
                sessao,
                usuario_id=usuario.id,
                area_id=qualidade.id,
            )

            usuario_id = (
                usuario.id
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documentos = (
                ca.listar_documentos_permitidos(
                    sessao,
                    usuario_id=usuario_id,
                )
            )

            self.assertEqual(
                [
                    item.codigo
                    for item
                    in documentos
                ],
                [
                    "POP-001",
                ],
            )

    def test_documento_geral_e_acessivel(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            gd.criar_documento(
                sessao,
                empresa_id=empresa.id,
                codigo="POL-001",
                titulo="Política Geral",
            )

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="João",
                email="joao@empresa.com",
            )

            usuario_id = (
                usuario.id
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documentos = (
                ca.listar_documentos_permitidos(
                    sessao,
                    usuario_id=usuario_id,
                )
            )

            self.assertEqual(
                len(
                    documentos
                ),
                1,
            )

            self.assertEqual(
                documentos[
                    0
                ].codigo,
                "POL-001",
            )

    def test_empresa_inativa_nao_libera_documentos(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            gd.criar_documento(
                sessao,
                empresa_id=empresa.id,
                codigo="POL-001",
                titulo="Documento geral",
            )

            usuario_id = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Admin",
                email="admin@empresa.com",
                perfil="administrador",
            ).id

        for ativa, quantidade in (
            (True, 1),
            (False, 0),
        ):
            with self.subTest(
                ativa=ativa
            ), banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                sessao.get(
                    Empresa,
                    empresa.id,
                ).ativa = ativa

                self.assertEqual(
                    len(
                        ca.listar_documentos_permitidos(
                            sessao,
                            usuario_id=usuario_id,
                        )
                    ),
                    quantidade,
                )

    def test_usuario_nao_acessa_outra_empresa(self):
        empresa_1 = (
            self.criar_empresa(
                nome="Empresa 1",
                slug="empresa-1",
            )
        )

        empresa_2 = (
            self.criar_empresa(
                nome="Empresa 2",
                slug="empresa-2",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            gd.criar_documento(
                sessao,
                empresa_id=empresa_2.id,
                codigo="SEGREDO-001",
                titulo="Documento Empresa 2",
            )

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa_1.id,
                nome="Usuário",
                email="usuario@empresa1.com",
                perfil="administrador",
            )

            usuario_id = (
                usuario.id
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documentos = (
                ca.listar_documentos_permitidos(
                    sessao,
                    usuario_id=usuario_id,
                )
            )

            self.assertEqual(
                documentos,
                (),
            )

    def test_usuario_inativo_nao_acessa_documentos(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            gd.criar_documento(
                sessao,
                empresa_id=empresa.id,
                codigo="POP-001",
                titulo="Documento",
            )

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Usuário",
                email="usuario@empresa.com",
            )

            ca.desativar_usuario(
                sessao,
                usuario_id=usuario.id,
            )

            usuario_id = (
                usuario.id
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documentos = (
                ca.listar_documentos_permitidos(
                    sessao,
                    usuario_id=usuario_id,
                )
            )

            self.assertEqual(
                documentos,
                (),
            )

    def test_alterar_perfil(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Maria",
                email="maria@empresa.com",
            )

            ca.alterar_perfil(
                sessao,
                usuario_id=usuario.id,
                perfil="gestor",
            )

            self.assertEqual(
                usuario.perfil,
                "gestor",
            )


if __name__ == "__main__":
    unittest.main()