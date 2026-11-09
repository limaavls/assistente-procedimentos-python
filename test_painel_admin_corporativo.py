import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

import banco
import painel_admin_corporativo as pac

from modelos import Empresa


BASE = Path(__file__).resolve().parent


class TestPainelAdminCorporativo(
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
            / "teste_painel_admin.db"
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

    def test_database_url_local(self):
        url = pac.database_url_local()

        self.assertTrue(
            url.startswith(
                "sqlite:///"
            )
        )

        self.assertIn(
            "assistente.db",
            url,
        )

    def test_listar_empresas(self):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            sessao.add(
                Empresa(
                    nome="Empresa B",
                    slug="empresa-b",
                )
            )

            sessao.add(
                Empresa(
                    nome="Empresa A",
                    slug="empresa-a",
                )
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            empresas = (
                pac.listar_empresas(
                    sessao
                )
            )

        self.assertEqual(
            len(
                empresas
            ),
            2,
        )

        self.assertEqual(
            [
                empresa.nome
                for empresa
                in empresas
            ],
            [
                "Empresa A",
                "Empresa B",
            ],
        )

    def test_dashboard_abre(self):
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
                    Path(
                        pac.__file__
                    )
                ),
                default_timeout=30,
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
                "Erros ao abrir o painel: "
                f"{erros}"
            ),
        )

        self.assertEqual(
            tela.title[
                0
            ].value,
            "🏢 Administração Corporativa",
        )

    def test_dashboard_mostra_abas(self):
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
                    Path(
                        pac.__file__
                    )
                ),
                default_timeout=30,
            )

            tela.run()

        self.assertEqual(
            len(
                tela.tabs
            ),
            6,
        )

        self.assertEqual(
            [
                aba.label
                for aba
                in tela.tabs
            ],
            [
                "Empresas",
                "Áreas",
                "Usuários",
                "Documentos",
                "Versões",
                "Auditoria",
            ],
        )


if __name__ == "__main__":
    unittest.main()
