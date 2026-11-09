import unittest

import banco
import controle_acesso as ca
import governanca_documental as gd
import autenticacao_corporativa as auth

from modelos import Empresa


class TestAutenticacaoCorporativa(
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
        nome,
        slug,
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

    def test_identidade_google(self):
        identidade = (
            auth.identidade_de_claims(
                {
                    "sub": "google-123",
                    "email": (
                        "VICTOR@EXEMPLO.COM"
                    ),
                    "name": "Victor Lima",
                }
            )
        )

        self.assertEqual(
            identidade.email,
            "victor@exemplo.com",
        )

        self.assertEqual(
            identidade.nome,
            "Victor Lima",
        )

        self.assertEqual(
            identidade.subject,
            "google-123",
        )

    def test_identidade_microsoft_por_preferred_username(self):
        identidade = (
            auth.identidade_de_claims(
                {
                    "sub": "microsoft-123",
                    "preferred_username": (
                        "victor@empresa.com"
                    ),
                    "name": "Victor",
                }
            )
        )

        self.assertEqual(
            identidade.email,
            "victor@empresa.com",
        )

    def test_rejeita_claim_sem_email(self):
        with self.assertRaisesRegex(
            auth.ErroAutenticacaoCorporativa,
            "e-mail",
        ):
            auth.identidade_de_claims(
                {
                    "sub": "123",
                    "name": "Sem E-mail",
                }
            )

    def test_lista_vinculo_ativo(self):
        empresa = (
            self.criar_empresa(
                nome="Empresa A",
                slug="empresa-a",
            )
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
                nome="Victor",
                email="victor@empresa.com",
                perfil="gestor",
            )

            ca.vincular_usuario_area(
                sessao,
                usuario_id=usuario.id,
                area_id=area.id,
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            vinculos = (
                auth.listar_vinculos_por_email(
                    sessao,
                    email=(
                        "VICTOR@EMPRESA.COM"
                    ),
                )
            )

        self.assertEqual(
            len(
                vinculos
            ),
            1,
        )

        vinculo = vinculos[
            0
        ]

        self.assertEqual(
            vinculo.empresa_nome,
            "Empresa A",
        )

        self.assertEqual(
            vinculo.perfil,
            "gestor",
        )

        self.assertEqual(
            vinculo.areas,
            (
                "Qualidade",
            ),
        )

    def test_usuario_inativo_nao_autentica(self):
        empresa = (
            self.criar_empresa(
                nome="Empresa",
                slug="empresa",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Victor",
                email="victor@empresa.com",
            )

            ca.desativar_usuario(
                sessao,
                usuario_id=usuario.id,
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            vinculos = (
                auth.listar_vinculos_por_email(
                    sessao,
                    email="victor@empresa.com",
                )
            )

        self.assertEqual(
            vinculos,
            (),
        )

    def test_empresa_inativa_nao_autentica(self):
        empresa = (
            self.criar_empresa(
                nome="Empresa",
                slug="empresa",
                ativa=True,
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Victor",
                email="victor@empresa.com",
            )

            empresa_banco = sessao.get(
                Empresa,
                empresa.id,
            )

            empresa_banco.ativa = False

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            vinculos = (
                auth.listar_vinculos_por_email(
                    sessao,
                    email="victor@empresa.com",
                )
            )

        self.assertEqual(
            vinculos,
            (),
        )

    def test_mesmo_email_pode_ter_duas_empresas(self):
        empresa_a = (
            self.criar_empresa(
                nome="Empresa A",
                slug="empresa-a",
            )
        )

        empresa_b = (
            self.criar_empresa(
                nome="Empresa B",
                slug="empresa-b",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            ca.criar_usuario(
                sessao,
                empresa_id=empresa_a.id,
                nome="Victor",
                email="victor@exemplo.com",
            )

            ca.criar_usuario(
                sessao,
                empresa_id=empresa_b.id,
                nome="Victor",
                email="victor@exemplo.com",
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            vinculos = (
                auth.listar_vinculos_por_email(
                    sessao,
                    email="victor@exemplo.com",
                )
            )

        self.assertEqual(
            len(
                vinculos
            ),
            2,
        )

        self.assertEqual(
            {
                item.empresa_nome
                for item
                in vinculos
            },
            {
                "Empresa A",
                "Empresa B",
            },
        )

    def test_resolver_vinculo_unico(self):
        empresa = (
            self.criar_empresa(
                nome="Empresa Única",
                slug="empresa-unica",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            ca.criar_usuario(
                sessao,
                empresa_id=empresa.id,
                nome="Victor",
                email="victor@empresa.com",
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            vinculo = (
                auth.resolver_vinculo_unico(
                    sessao,
                    email="victor@empresa.com",
                )
            )

        self.assertEqual(
            vinculo.empresa_nome,
            "Empresa Única",
        )

    def test_resolver_sem_vinculo_falha(self):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            with self.assertRaisesRegex(
                auth.ErroAutenticacaoCorporativa,
                "não possui acesso",
            ):
                auth.resolver_vinculo_unico(
                    sessao,
                    email="naoexiste@empresa.com",
                )

    def test_resolver_multiplas_empresas_exige_escolha(self):
        empresa_a = (
            self.criar_empresa(
                nome="Empresa A",
                slug="empresa-a",
            )
        )

        empresa_b = (
            self.criar_empresa(
                nome="Empresa B",
                slug="empresa-b",
            )
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            ca.criar_usuario(
                sessao,
                empresa_id=empresa_a.id,
                nome="Victor",
                email="victor@empresa.com",
            )

            ca.criar_usuario(
                sessao,
                empresa_id=empresa_b.id,
                nome="Victor",
                email="victor@empresa.com",
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            with self.assertRaisesRegex(
                auth.ErroAutenticacaoCorporativa,
                "mais de uma empresa",
            ):
                auth.resolver_vinculo_unico(
                    sessao,
                    email="victor@empresa.com",
                )

    def test_localizar_vinculo_autorizado(self):
        vinculo = (
            auth.VinculoCorporativo(
                usuario_id="u1",
                empresa_id="e1",
                empresa_nome="Empresa",
                empresa_slug="empresa",
                nome="Victor",
                email="victor@empresa.com",
                perfil="administrador",
                areas=(),
            )
        )

        resultado = (
            auth.localizar_vinculo(
                (
                    vinculo,
                ),
                empresa_id="e1",
            )
        )

        self.assertEqual(
            resultado.usuario_id,
            "u1",
        )

    def test_localizar_empresa_nao_autorizada_falha(self):
        vinculo = (
            auth.VinculoCorporativo(
                usuario_id="u1",
                empresa_id="e1",
                empresa_nome="Empresa",
                empresa_slug="empresa",
                nome="Victor",
                email="victor@empresa.com",
                perfil="administrador",
                areas=(),
            )
        )

        with self.assertRaisesRegex(
            auth.ErroAutenticacaoCorporativa,
            "não possui",
        ):
            auth.localizar_vinculo(
                (
                    vinculo,
                ),
                empresa_id="empresa-invasora",
            )


if __name__ == "__main__":
    unittest.main()