import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

import banco
from modelos import Empresa


class TestBanco(
    unittest.TestCase
):

    def test_normaliza_postgresql(self):
        resultado = (
            banco.normalizar_database_url(
                "postgresql://usuario:senha@localhost/base"
            )
        )

        self.assertEqual(
            resultado,
            (
                "postgresql+psycopg://"
                "usuario:senha@localhost/base"
            ),
        )

    def test_preserva_postgresql_psycopg(self):
        valor = (
            "postgresql+psycopg://"
            "usuario:senha@localhost/base"
        )

        self.assertEqual(
            banco.normalizar_database_url(
                valor
            ),
            valor,
        )

    def test_aceita_sqlite_para_testes(self):
        valor = (
            "sqlite:///:memory:"
        )

        self.assertEqual(
            banco.normalizar_database_url(
                valor
            ),
            valor,
        )

    def test_rejeita_url_invalida(self):
        with self.assertRaises(
            banco.ErroBanco
        ):
            banco.normalizar_database_url(
                "mysql://localhost/base"
            )

    def test_carrega_database_url_do_env(self):
        with TemporaryDirectory() as pasta:
            base = Path(
                pasta
            )

            (
                base
                / ".env"
            ).write_text(
                (
                    "DATABASE_URL="
                    "postgresql://arquivo:arquivo@localhost/arquivo\n"
                ),
                encoding="utf-8",
            )

            with patch.dict(
                os.environ,
                {
                    "DATABASE_URL": (
                        "postgresql://env:env@localhost/env"
                    )
                },
                clear=True,
            ):
                resultado = (
                    banco.carregar_database_url(
                        base=base
                    )
                )

        self.assertEqual(
            resultado,
            (
                "postgresql+psycopg://"
                "env:env@localhost/env"
            ),
        )

    def test_url_opcional_pode_ser_ausente(self):
        with TemporaryDirectory() as pasta:
            base = Path(
                pasta
            )

            with patch.dict(
                os.environ,
                {},
                clear=True,
            ):
                resultado = (
                    banco.carregar_database_url(
                        base=base,
                        obrigatoria=False,
                    )
                )

        self.assertIsNone(
            resultado
        )

    def test_url_obrigatoria_ausente_falha(self):
        with TemporaryDirectory() as pasta:
            base = Path(
                pasta
            )

            with patch.dict(
                os.environ,
                {},
                clear=True,
            ):
                with self.assertRaises(
                    banco.ErroBanco
                ):
                    banco.carregar_database_url(
                        base=base
                    )

    def test_cria_tabela_empresa_e_persiste(self):
        engine = (
            banco.criar_engine_banco(
                "sqlite:///:memory:"
            )
        )

        banco.criar_tabelas(
            engine
        )

        fabrica = (
            banco.criar_fabrica_sessoes(
                engine
            )
        )

        with banco.abrir_sessao(
            fabrica
        ) as sessao:
            empresa = Empresa(
                nome="Empresa Teste",
                slug="empresa-teste",
            )

            sessao.add(
                empresa
            )

        with banco.abrir_sessao(
            fabrica
        ) as sessao:
            resultado = (
                sessao.scalar(
                    select(
                        Empresa
                    ).where(
                        Empresa.slug
                        == "empresa-teste"
                    )
                )
            )

            self.assertIsNotNone(
                resultado
            )

            self.assertEqual(
                resultado.nome,
                "Empresa Teste",
            )

            self.assertTrue(
                resultado.ativa
            )

            self.assertEqual(
                len(
                    resultado.id
                ),
                36,
            )

    def test_slug_empresa_e_unico(self):
        engine = (
            banco.criar_engine_banco(
                "sqlite:///:memory:"
            )
        )

        banco.criar_tabelas(
            engine
        )

        fabrica = (
            banco.criar_fabrica_sessoes(
                engine
            )
        )

        with banco.abrir_sessao(
            fabrica
        ) as sessao:
            sessao.add(
                Empresa(
                    nome="Empresa Um",
                    slug="mesma-empresa",
                )
            )

        with self.assertRaises(
            IntegrityError
        ):
            with banco.abrir_sessao(
                fabrica
            ) as sessao:
                sessao.add(
                    Empresa(
                        nome="Empresa Dois",
                        slug="mesma-empresa",
                    )
                )

    def test_rollback_em_erro(self):
        engine = (
            banco.criar_engine_banco(
                "sqlite:///:memory:"
            )
        )

        banco.criar_tabelas(
            engine
        )

        fabrica = (
            banco.criar_fabrica_sessoes(
                engine
            )
        )

        with self.assertRaises(
            RuntimeError
        ):
            with banco.abrir_sessao(
                fabrica
            ) as sessao:
                sessao.add(
                    Empresa(
                        nome="Não Persistir",
                        slug="nao-persistir",
                    )
                )

                raise RuntimeError(
                    "Erro simulado."
                )

        with banco.abrir_sessao(
            fabrica
        ) as sessao:
            resultado = (
                sessao.scalar(
                    select(
                        Empresa
                    ).where(
                        Empresa.slug
                        == "nao-persistir"
                    )
                )
            )

        self.assertIsNone(
            resultado
        )


if __name__ == "__main__":
    unittest.main()