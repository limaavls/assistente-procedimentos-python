import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import streamlit as st
from sqlalchemy import select
from streamlit.testing.v1 import AppTest

import autenticacao_corporativa as auth
import auditoria
import banco
import chat_corporativo as cc
import controle_acesso as ca
import governanca_documental as gd

from modelos import (
    Empresa,
    RegistroAuditoria,
)


BASE = Path(__file__).resolve().parent


class TestChatCorporativo(
    unittest.TestCase
):

    def setUp(self):
        self.pasta_temporaria = (
            TemporaryDirectory(
                ignore_cleanup_errors=True
            )
        )

        self.caminho_banco = (
            Path(
                self.pasta_temporaria.name
            )
            / "teste_chat.db"
        )

        self.database_url = (
            "sqlite:///"
            + self.caminho_banco.as_posix()
        )

        self.engine = (
            banco.criar_engine_banco(
                self.database_url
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
        st.cache_resource.clear()

        self.engine.dispose()

        self.pasta_temporaria.cleanup()

    def criar_base_minima(
        self,
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            empresa = Empresa(
                nome="Empresa Teste",
                slug="empresa-teste",
            )

            sessao.add(
                empresa
            )

            sessao.flush()

            area = gd.criar_area(
                sessao,
                empresa_id=(
                    empresa.id
                ),
                nome="Qualidade",
            )

            usuario = (
                ca.criar_usuario(
                    sessao,
                    empresa_id=(
                        empresa.id
                    ),
                    nome="Maria",
                    email=(
                        "maria@empresa.com"
                    ),
                    perfil="colaborador",
                )
            )

            ca.vincular_usuario_area(
                sessao,
                usuario_id=(
                    usuario.id
                ),
                area_id=(
                    area.id
                ),
            )

            empresa_id = (
                empresa.id
            )

            usuario_id = (
                usuario.id
            )

        return (
            empresa_id,
            usuario_id,
        )

    def test_database_url_local(self):
        url = (
            cc.database_url_local()
        )

        self.assertTrue(
            url.startswith(
                "sqlite:///"
            )
        )

    def test_listar_vinculos_identidade(self):
        self.criar_base_minima()

        claims = {
            "sub": "google-maria",
            "email": (
                "maria@empresa.com"
            ),
            "name": "Maria",
        }

        vinculos = (
            cc.listar_vinculos_identidade(
                self.fabrica,
                claims,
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
            vinculo.nome,
            "Maria",
        )

        self.assertEqual(
            vinculo.perfil,
            "colaborador",
        )

        self.assertEqual(
            vinculo.areas,
            (
                "Qualidade",
            ),
        )

    def test_seleciona_vinculo_unico(self):
        vinculo = (
            auth.VinculoCorporativo(
                usuario_id="u1",
                empresa_id="e1",
                empresa_nome="Empresa",
                empresa_slug="empresa",
                nome="Maria",
                email="maria@empresa.com",
                perfil="colaborador",
                areas=(
                    "Qualidade",
                ),
            )
        )

        resultado = (
            cc.selecionar_vinculo(
                (
                    vinculo,
                )
            )
        )

        self.assertEqual(
            resultado.usuario_id,
            "u1",
        )

    def test_multiplos_vinculos_exigem_empresa(self):
        vinculo_a = (
            auth.VinculoCorporativo(
                usuario_id="u1",
                empresa_id="e1",
                empresa_nome="Empresa A",
                empresa_slug="empresa-a",
                nome="Victor",
                email="victor@empresa.com",
                perfil="administrador",
                areas=(),
            )
        )

        vinculo_b = (
            auth.VinculoCorporativo(
                usuario_id="u2",
                empresa_id="e2",
                empresa_nome="Empresa B",
                empresa_slug="empresa-b",
                nome="Victor",
                email="victor@empresa.com",
                perfil="administrador",
                areas=(),
            )
        )

        with self.assertRaisesRegex(
            auth.ErroAutenticacaoCorporativa,
            "Selecione",
        ):
            cc.selecionar_vinculo(
                (
                    vinculo_a,
                    vinculo_b,
                )
            )

    def test_multiplos_vinculos_seleciona_empresa_autorizada(self):
        vinculo_a = (
            auth.VinculoCorporativo(
                usuario_id="u1",
                empresa_id="e1",
                empresa_nome="Empresa A",
                empresa_slug="empresa-a",
                nome="Victor",
                email="victor@empresa.com",
                perfil="administrador",
                areas=(),
            )
        )

        vinculo_b = (
            auth.VinculoCorporativo(
                usuario_id="u2",
                empresa_id="e2",
                empresa_nome="Empresa B",
                empresa_slug="empresa-b",
                nome="Victor",
                email="victor@empresa.com",
                perfil="administrador",
                areas=(),
            )
        )

        resultado = (
            cc.selecionar_vinculo(
                (
                    vinculo_a,
                    vinculo_b,
                ),
                empresa_id="e2",
            )
        )

        self.assertEqual(
            resultado.usuario_id,
            "u2",
        )

        self.assertEqual(
            resultado.empresa_nome,
            "Empresa B",
        )

    def test_sem_vinculo_falha(self):
        with self.assertRaisesRegex(
            auth.ErroAutenticacaoCorporativa,
            "não possui acesso",
        ):
            cc.selecionar_vinculo(
                ()
            )

    def test_registrar_auditoria_segura(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_base_minima()

        resultado = (
            cc.registrar_auditoria_segura(
                self.fabrica,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                evento="login",
            )
        )

        self.assertTrue(
            resultado
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registros = (
                sessao.scalars(
                    select(
                        RegistroAuditoria
                    )
                )
                .all()
            )

        self.assertEqual(
            len(
                registros
            ),
            1,
        )

        self.assertEqual(
            registros[
                0
            ].evento,
            "login",
        )

    def test_registrar_auditoria_segura_nao_propaga_erro(self):
        resultado = (
            cc.registrar_auditoria_segura(
                self.fabrica,
                empresa_id=(
                    "empresa-inexistente"
                ),
                usuario_id=None,
                evento="login",
            )
        )

        self.assertFalse(
            resultado
        )

    def test_modos_interface(self):
        self.assertEqual(
            cc.MODOS_INTERFACE[
                cc.MODO_PALAVRAS
            ],
            "palavras",
        )

        self.assertEqual(
            cc.MODOS_INTERFACE[
                cc.MODO_SEMANTICO
            ],
            "semantica",
        )

        self.assertEqual(
            cc.MODOS_INTERFACE[
                cc.MODO_HIBRIDO
            ],
            "hibrida",
        )

    def test_tela_sem_login_abre(self):
        st.cache_resource.clear()

        with patch.dict(
            os.environ,
            {
                "DATABASE_URL": (
                    self.database_url
                )
            },
        ):
            tela = AppTest.from_file(
                str(
                    BASE
                    / "chat_corporativo.py"
                ),
                default_timeout=15,
            )

            tela.run()

        erros = [
            str(
                item.value
            )
            for item
            in tela.exception
        ]

        self.assertEqual(
            erros,
            [],
            (
                "Erro na tela de login: "
                f"{erros}"
            ),
        )

        self.assertEqual(
            tela.title[
                0
            ].value,
            "🏢 Assistente Corporativo",
        )

        botoes = [
            item.label
            for item
            in tela.button
        ]

        self.assertIn(
            "Entrar com Google",
            botoes,
        )


if __name__ == "__main__":
    unittest.main()