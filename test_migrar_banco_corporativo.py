import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import banco
import controle_acesso as ca
import governanca_documental as gd
import migrar_banco_corporativo as mbc

from modelos import Empresa


class TestMigrarBancoCorporativo(
    unittest.TestCase
):

    def setUp(self):
        self.origem_engine = (
            banco.criar_engine_banco(
                "sqlite:///:memory:"
            )
        )

        self.destino_engine = (
            banco.criar_engine_banco(
                "sqlite:///:memory:"
            )
        )

        banco.criar_tabelas(
            self.origem_engine
        )

        banco.criar_tabelas(
            self.destino_engine
        )

        self.origem = (
            banco.criar_fabrica_sessoes(
                self.origem_engine
            )
        )

        self.destino = (
            banco.criar_fabrica_sessoes(
                self.destino_engine
            )
        )

    def tearDown(self):
        self.origem_engine.dispose()

        self.destino_engine.dispose()

    def criar_base_origem(
        self,
    ):
        with banco.abrir_sessao(
            self.origem
        ) as sessao:
            empresa = Empresa(
                nome="Indústria Demo",
                slug="industria-demo",
            )

            sessao.add(
                empresa
            )

            sessao.flush()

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
                perfil="colaborador",
            )

            ca.vincular_usuario_area(
                sessao,
                usuario_id=usuario.id,
                area_id=area.id,
            )

            documento = (
                gd.criar_documento(
                    sessao,
                    empresa_id=empresa.id,
                    area_id=area.id,
                    codigo="POP-001",
                    titulo="Higienização",
                    tipo="POP",
                )
            )

            versao = (
                gd.criar_nova_versao(
                    sessao,
                    documento_id=documento.id,
                    texto_extraido=(
                        "Procedimento de higienização."
                    ),
                )
            )

            gd.publicar_versao(
                sessao,
                versao_id=versao.id,
            )

    def test_banco_destino_vazio(self):
        with banco.abrir_sessao(
            self.destino
        ) as sessao:
            self.assertTrue(
                mbc.banco_destino_vazio(
                    sessao
                )
            )

    def test_migra_todos_registros(self):
        self.criar_base_origem()

        resultado = mbc.migrar_dados(
            self.origem,
            self.destino,
        )

        self.assertEqual(
            resultado[
                "empresas"
            ],
            1,
        )

        self.assertEqual(
            resultado[
                "areas"
            ],
            1,
        )

        self.assertEqual(
            resultado[
                "usuarios"
            ],
            1,
        )

        self.assertEqual(
            resultado[
                "documentos_corporativos"
            ],
            1,
        )

        self.assertEqual(
            resultado[
                "versoes_documento"
            ],
            1,
        )

        self.assertEqual(
            resultado[
                "usuario_areas"
            ],
            1,
        )

    def test_contagens_finais_sao_iguais(self):
        self.criar_base_origem()

        mbc.migrar_dados(
            self.origem,
            self.destino,
        )

        origem, destino = (
            mbc.verificar_migracao(
                self.origem,
                self.destino,
            )
        )

        self.assertEqual(
            origem,
            destino,
        )

    def test_destino_com_dados_cancela(self):
        self.criar_base_origem()

        with banco.abrir_sessao(
            self.destino
        ) as sessao:
            sessao.add(
                Empresa(
                    nome="Existente",
                    slug="existente",
                )
            )

        with self.assertRaisesRegex(
            mbc.ErroMigracao,
            "não está vazio",
        ):
            mbc.migrar_dados(
                self.origem,
                self.destino,
            )

    def test_database_url_sqlite(self):
        with TemporaryDirectory() as pasta:
            caminho = (
                Path(
                    pasta
                )
                / "teste.db"
            )

            caminho.touch()

            resultado = (
                mbc.database_url_sqlite(
                    caminho
                )
            )

        self.assertTrue(
            resultado.startswith(
                "sqlite:///"
            )
        )

        self.assertIn(
            "teste.db",
            resultado,
        )

    def test_database_url_sqlite_rejeita_arquivo_ausente(self):
        with TemporaryDirectory() as pasta:
            caminho = (
                Path(
                    pasta
                )
                / "nao_existe.db"
            )

            with self.assertRaisesRegex(
                mbc.ErroMigracao,
                "não encontrado",
            ):
                mbc.database_url_sqlite(
                    caminho
                )


if __name__ == "__main__":
    unittest.main()