import unittest
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

import banco
from modelos import (
    Area,
    Documento,
    Empresa,
    VersaoDocumento,
)


class TestModelosDocumentos(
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

        return empresa

    def test_cria_area_vinculada_a_empresa(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            area = Area(
                empresa_id=(
                    empresa.id
                ),
                nome="Qualidade",
                descricao=(
                    "Gestão da qualidade."
                ),
            )

            sessao.add(
                area
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            encontrada = (
                sessao.scalar(
                    select(
                        Area
                    ).where(
                        Area.nome
                        == "Qualidade"
                    )
                )
            )

            self.assertIsNotNone(
                encontrada
            )

            self.assertEqual(
                encontrada.empresa_id,
                empresa.id,
            )

    def test_mesma_area_pode_existir_em_empresas_diferentes(self):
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
            sessao.add_all(
                [
                    Area(
                        empresa_id=(
                            empresa_1.id
                        ),
                        nome="Qualidade",
                    ),
                    Area(
                        empresa_id=(
                            empresa_2.id
                        ),
                        nome="Qualidade",
                    ),
                ]
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            areas = (
                sessao.scalars(
                    select(
                        Area
                    ).where(
                        Area.nome
                        == "Qualidade"
                    )
                )
                .all()
            )

            self.assertEqual(
                len(
                    areas
                ),
                2,
            )

    def test_nao_permite_area_duplicada_na_mesma_empresa(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            sessao.add(
                Area(
                    empresa_id=(
                        empresa.id
                    ),
                    nome="Produção",
                )
            )

        with self.assertRaises(
            IntegrityError
        ):
            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                sessao.add(
                    Area(
                        empresa_id=(
                            empresa.id
                        ),
                        nome="Produção",
                    )
                )

    def test_cria_documento_com_codigo_e_area(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            area = Area(
                empresa_id=(
                    empresa.id
                ),
                nome="Produção",
            )

            sessao.add(
                area
            )

            sessao.flush()

            documento = Documento(
                empresa_id=(
                    empresa.id
                ),
                area_id=(
                    area.id
                ),
                codigo="POP-001",
                titulo=(
                    "Higienização da Linha"
                ),
                tipo="POP",
            )

            sessao.add(
                documento
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            encontrado = (
                sessao.scalar(
                    select(
                        Documento
                    ).where(
                        Documento.codigo
                        == "POP-001"
                    )
                )
            )

            self.assertIsNotNone(
                encontrado
            )

            self.assertEqual(
                encontrado.titulo,
                "Higienização da Linha",
            )

            self.assertEqual(
                encontrado.tipo,
                "POP",
            )

    def test_mesmo_codigo_pode_existir_em_empresas_diferentes(self):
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
            sessao.add_all(
                [
                    Documento(
                        empresa_id=(
                            empresa_1.id
                        ),
                        codigo="POP-001",
                        titulo="Documento Um",
                    ),
                    Documento(
                        empresa_id=(
                            empresa_2.id
                        ),
                        codigo="POP-001",
                        titulo="Documento Dois",
                    ),
                ]
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documentos = (
                sessao.scalars(
                    select(
                        Documento
                    ).where(
                        Documento.codigo
                        == "POP-001"
                    )
                )
                .all()
            )

            self.assertEqual(
                len(
                    documentos
                ),
                2,
            )

    def test_codigo_documento_e_unico_por_empresa(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            sessao.add(
                Documento(
                    empresa_id=(
                        empresa.id
                    ),
                    codigo="POP-010",
                    titulo="Primeiro",
                )
            )

        with self.assertRaises(
            IntegrityError
        ):
            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                sessao.add(
                    Documento(
                        empresa_id=(
                            empresa.id
                        ),
                        codigo="POP-010",
                        titulo="Segundo",
                    )
                )

    def test_cria_versao_vigente(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documento = Documento(
                empresa_id=(
                    empresa.id
                ),
                codigo="POP-020",
                titulo=(
                    "Controle de Equipamento"
                ),
            )

            sessao.add(
                documento
            )

            sessao.flush()

            versao = VersaoDocumento(
                documento_id=(
                    documento.id
                ),
                numero=1,
                status="vigente",
                nome_arquivo=(
                    "POP-020-v1.pdf"
                ),
                texto_extraido=(
                    "Conteúdo do procedimento."
                ),
                data_vigencia=date(
                    2026,
                    10,
                    1,
                ),
                data_revisao_prevista=date(
                    2027,
                    10,
                    1,
                ),
                responsavel="Qualidade",
                aprovador=(
                    "Gerente da Qualidade"
                ),
            )

            sessao.add(
                versao
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            encontrada = (
                sessao.scalar(
                    select(
                        VersaoDocumento
                    ).where(
                        VersaoDocumento.numero
                        == 1
                    )
                )
            )

            self.assertIsNotNone(
                encontrada
            )

            self.assertEqual(
                encontrada.status,
                "vigente",
            )

            self.assertEqual(
                encontrada.data_vigencia,
                date(
                    2026,
                    10,
                    1,
                ),
            )

    def test_numero_versao_e_unico_por_documento(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documento = Documento(
                empresa_id=(
                    empresa.id
                ),
                codigo="IT-001",
                titulo="Instrução",
            )

            sessao.add(
                documento
            )

            sessao.flush()

            documento_id = (
                documento.id
            )

            sessao.add(
                VersaoDocumento(
                    documento_id=(
                        documento_id
                    ),
                    numero=1,
                )
            )

        with self.assertRaises(
            IntegrityError
        ):
            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                sessao.add(
                    VersaoDocumento(
                        documento_id=(
                            documento_id
                        ),
                        numero=1,
                    )
                )

    def test_status_de_versao_invalido_e_rejeitado(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documento = Documento(
                empresa_id=(
                    empresa.id
                ),
                codigo="MAN-001",
                titulo="Manual",
            )

            sessao.add(
                documento
            )

            sessao.flush()

            documento_id = (
                documento.id
            )

        with self.assertRaises(
            IntegrityError
        ):
            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:
                sessao.add(
                    VersaoDocumento(
                        documento_id=(
                            documento_id
                        ),
                        numero=1,
                        status="qualquer_status",
                    )
                )

    def test_documento_pode_ter_varias_versoes(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documento = Documento(
                empresa_id=(
                    empresa.id
                ),
                codigo="POP-100",
                titulo=(
                    "Procedimento de Teste"
                ),
            )

            sessao.add(
                documento
            )

            sessao.flush()

            documento_id = (
                documento.id
            )

            sessao.add_all(
                [
                    VersaoDocumento(
                        documento_id=(
                            documento_id
                        ),
                        numero=1,
                        status="obsoleta",
                    ),
                    VersaoDocumento(
                        documento_id=(
                            documento_id
                        ),
                        numero=2,
                        status="vigente",
                    ),
                ]
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documento = (
                sessao.scalar(
                    select(
                        Documento
                    ).where(
                        Documento.id
                        == documento_id
                    )
                )
            )

            self.assertEqual(
                len(
                    documento.versoes
                ),
                2,
            )

            self.assertEqual(
                documento.versoes[
                    0
                ].numero,
                1,
            )

            self.assertEqual(
                documento.versoes[
                    1
                ].numero,
                2,
            )

    def test_relacionamentos_preservam_empresa(self):
        empresa = (
            self.criar_empresa()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            area = Area(
                empresa_id=(
                    empresa.id
                ),
                nome="Qualidade",
            )

            documento = Documento(
                empresa_id=(
                    empresa.id
                ),
                codigo="POP-200",
                titulo="Auditoria",
            )

            area.documentos.append(
                documento
            )

            sessao.add(
                area
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            documento = (
                sessao.scalar(
                    select(
                        Documento
                    ).where(
                        Documento.codigo
                        == "POP-200"
                    )
                )
            )

            self.assertEqual(
                documento.empresa_id,
                empresa.id,
            )

            self.assertEqual(
                documento.area.nome,
                "Qualidade",
            )


if __name__ == "__main__":
    unittest.main()