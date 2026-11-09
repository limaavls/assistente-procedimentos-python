import unittest

from datetime import date

import banco

import controle_acesso as ca

import governanca_documental as gd

from base_corporativa import (

    DocumentoCorporativoBusca,

    documentos_para_busca,

    mapa_fontes_corporativas,

    montar_base_corporativa,

)

from modelos import Empresa

class TestBaseCorporativa(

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

    def criar_documento_vigente(

        self,

        sessao,

        *,

        empresa_id,

        codigo,

        titulo,

        texto,

        area_id=None,

        numero_versoes=1,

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

        ultima = None

        for indice in range(

            numero_versoes

        ):

            versao = (

                gd.criar_nova_versao(

                    sessao,

                    documento_id=(

                        documento.id

                    ),

                    texto_extraido=(

                        (

                            f"Conteúdo antigo {indice + 1}"

                        )

                        if (

                            indice

                            < numero_versoes - 1

                        )

                        else texto

                    ),

                )

            )

            gd.publicar_versao(

                sessao,

                versao_id=versao.id,

                data_vigencia=date(

                    2026,

                    10,

                    1 + indice,

                ),

            )

            ultima = versao

        return (

            documento,

            ultima,

        )

    def test_admin_recebe_documentos_da_empresa(self):

        empresa = (

            self.criar_empresa()

        )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            self.criar_documento_vigente(

                sessao,

                empresa_id=empresa.id,

                codigo="POP-001",

                titulo="Documento Um",

                texto="Conteúdo um.",

            )

            self.criar_documento_vigente(

                sessao,

                empresa_id=empresa.id,

                codigo="POP-002",

                titulo="Documento Dois",

                texto="Conteúdo dois.",

            )

            admin = ca.criar_usuario(

                sessao,

                empresa_id=empresa.id,

                nome="Administrador",

                email="admin@empresa.com",

                perfil="administrador",

            )

            usuario_id = (

                admin.id

            )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                len(

                    base

                ),

                2,

            )

            self.assertEqual(

                [

                    item.codigo

                    for item

                    in base

                ],

                [

                    "POP-001",

                    "POP-002",

                ],

            )

    def test_colaborador_recebe_somente_area_permitida(self):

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

            self.criar_documento_vigente(

                sessao,

                empresa_id=empresa.id,

                area_id=qualidade.id,

                codigo="POP-QUAL",

                titulo="Qualidade",

                texto="Texto da qualidade.",

            )

            self.criar_documento_vigente(

                sessao,

                empresa_id=empresa.id,

                area_id=producao.id,

                codigo="POP-PROD",

                titulo="Produção",

                texto="Texto da produção.",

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

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                len(

                    base

                ),

                1,

            )

            self.assertEqual(

                base[

                    0

                ].codigo,

                "POP-QUAL",

            )

    def test_documento_geral_entra_na_base(self):

        empresa = (

            self.criar_empresa()

        )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            self.criar_documento_vigente(

                sessao,

                empresa_id=empresa.id,

                codigo="POL-001",

                titulo="Política Geral",

                texto="Regra geral.",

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

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                len(

                    base

                ),

                1,

            )

            self.assertEqual(

                base[

                    0

                ].codigo,

                "POL-001",

            )

    def test_outra_empresa_nao_entra_na_base(self):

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

            self.criar_documento_vigente(

                sessao,

                empresa_id=empresa_2.id,

                codigo="SEGREDO",

                titulo="Documento Secreto",

                texto="Não pode aparecer.",

            )

            usuario = ca.criar_usuario(

                sessao,

                empresa_id=empresa_1.id,

                nome="Admin",

                email="admin@empresa1.com",

                perfil="administrador",

            )

            usuario_id = (

                usuario.id

            )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                base,

                (),

            )

    def test_somente_versao_vigente_entra(self):

        empresa = (

            self.criar_empresa()

        )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            documento, vigente = (

                self.criar_documento_vigente(

                    sessao,

                    empresa_id=empresa.id,

                    codigo="POP-010",

                    titulo="Procedimento",

                    texto="CONTEÚDO ATUAL",

                    numero_versoes=3,

                )

            )

            admin = ca.criar_usuario(

                sessao,

                empresa_id=empresa.id,

                nome="Admin",

                email="admin@empresa.com",

                perfil="administrador",

            )

            usuario_id = (

                admin.id

            )

            versao_vigente_id = (

                vigente.id

            )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                len(

                    base

                ),

                1,

            )

            self.assertEqual(

                base[

                    0

                ].versao_id,

                versao_vigente_id,

            )

            self.assertEqual(

                base[

                    0

                ].numero_versao,

                3,

            )

            self.assertEqual(

                base[

                    0

                ].texto,

                "CONTEÚDO ATUAL",

            )

            self.assertNotIn(

                "Conteúdo antigo",

                base[

                    0

                ].texto,

            )

    def test_rascunho_sem_vigente_nao_entra(self):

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

                    "Ainda não aprovado."

                ),

            )

            admin = ca.criar_usuario(

                sessao,

                empresa_id=empresa.id,

                nome="Admin",

                email="admin@empresa.com",

                perfil="administrador",

            )

            usuario_id = (

                admin.id

            )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                base,

                (),

            )

    def test_vigente_sem_texto_nao_entra(self):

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

                    codigo="POP-VAZIO",

                    titulo="Sem texto",

                )

            )

            versao = (

                gd.criar_nova_versao(

                    sessao,

                    documento_id=documento.id,

                    texto_extraido="   ",

                )

            )

            admin = ca.criar_usuario(

                sessao,

                empresa_id=empresa.id,

                nome="Admin",

                email="admin@empresa.com",

                perfil="administrador",

            )

            usuario_id = (

                admin.id

            )

            versao_id = (

                versao.id

            )

            with self.assertRaisesRegex(

                gd.ErroGovernanca,

                "não possui conteúdo textual",

            ):

                gd.publicar_versao(

                    sessao,

                    versao_id=versao.id,

                )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            versao = (

                gd.obter_versao(

                    sessao,

                    versao_id,

                )

            )

            self.assertEqual(

                versao.status,

                "rascunho",

            )

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                base,

                (),

            )

    def test_caminho_virtual_identifica_codigo_e_versao(self):

        empresa = (

            self.criar_empresa()

        )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            self.criar_documento_vigente(

                sessao,

                empresa_id=empresa.id,

                codigo="POP-001",

                titulo="Teste",

                texto="Texto.",

                numero_versoes=2,

            )

            admin = ca.criar_usuario(

                sessao,

                empresa_id=empresa.id,

                nome="Admin",

                email="admin@empresa.com",

                perfil="administrador",

            )

            usuario_id = (

                admin.id

            )

        with banco.abrir_sessao(

            self.fabrica

        ) as sessao:

            base = (

                montar_base_corporativa(

                    sessao,

                    usuario_id=usuario_id,

                )

            )

            self.assertEqual(

                base[

                    0

                ].caminho_virtual.name,

                "POP-001__v2.txt",

            )

    def test_converte_para_contrato_das_buscas(self):

        item = DocumentoCorporativoBusca(

            caminho_virtual=(

                __import__(

                    "pathlib"

                ).Path(

                    "POP-001__v1.txt"

                )

            ),

            empresa_id="empresa",

            documento_id="documento",

            versao_id="versao",

            codigo="POP-001",

            titulo="Teste",

            tipo="POP",

            area="Qualidade",

            numero_versao=1,

            data_vigencia=None,

            texto="Conteúdo.",

        )

        resultado = (

            documentos_para_busca(

                [

                    item

                ]

            )

        )

        self.assertEqual(

            len(

                resultado

            ),

            1,

        )

        self.assertEqual(

            resultado[

                0

            ][

                0

            ].name,

            "POP-001__v1.txt",

        )

        self.assertEqual(

            resultado[

                0

            ][

                1

            ],

            "Conteúdo.",

        )

    def test_mapa_preserva_metadados(self):

        item = DocumentoCorporativoBusca(

            caminho_virtual=(

                __import__(

                    "pathlib"

                ).Path(

                    "POP-001__v3.txt"

                )

            ),

            empresa_id="empresa",

            documento_id="documento",

            versao_id="versao",

            codigo="POP-001",

            titulo="Higienização",

            tipo="POP",

            area="Produção",

            numero_versao=3,

            data_vigencia=date(

                2026,

                10,

                28,

            ),

            texto="Conteúdo.",

        )

        mapa = (

            mapa_fontes_corporativas(

                [

                    item

                ]

            )

        )

        fonte = mapa[

            "pop-001__v3.txt"

        ]

        self.assertEqual(

            fonte.codigo,

            "POP-001",

        )

        self.assertEqual(

            fonte.titulo,

            "Higienização",

        )

        self.assertEqual(

            fonte.numero_versao,

            3,

        )

if __name__ == "__main__":

    unittest.main()