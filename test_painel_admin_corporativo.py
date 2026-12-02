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


OPERADOR = "operador@plataforma.com"


class UsuarioSimulado(dict):
    """Imita st.user: mapeamento de claims com is_logged_in."""

    def __init__(self, logado=True, **claims):
        super().__init__(claims)
        self.is_logged_in = logado


def operador_logado(email=OPERADOR, verificado=True):
    return UsuarioSimulado(email=email, email_verified=verificado, sub="1")


ABAS_ESPERADAS = (
    "Empresas",
    "Áreas",
    "Usuários",
    "Documentos",
    "Versões",
    "Auditoria",
    "Métricas e Indicadores",
)


SECOES_METRICAS_ESPERADAS = (
    "Visão geral",
    "Usuários",
    "Tokens e modelos",
    "Custos financeiros",
    "Desempenho",
    "Exportação",
)


class TestPainelAdminCorporativo(
    unittest.TestCase
):

    def setUp(self):

        self.pasta_temporaria = (
            TemporaryDirectory(
                ignore_cleanup_errors=True
            )
        )

        self.addCleanup(
            self.pasta_temporaria.cleanup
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

        self.addCleanup(
            self.engine.dispose
        )

        self.addCleanup(
            st.cache_resource.clear
        )

        banco.criar_tabelas(
            self.engine
        )

        self.fabrica = (
            banco.criar_fabrica_sessoes(
                self.engine
            )
        )

        st.cache_resource.clear()

    def criar_empresa_teste(
        self,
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

            sessao.add(empresa)

            sessao.flush()

            return empresa.id

    def executar_dashboard(
        self,
        usuario=None,
        operadores=OPERADOR,
    ):

        """
        Executa o painel utilizando exclusivamente
        o banco SQLite temporário do teste.

        Reutiliza o engine criado no setUp,
        evitando conexões adicionais não controladas.

        Por padrão, entra como operador autorizado.
        """

        with patch.dict(

            os.environ,

            {
                "DATABASE_URL": (
                    self.database_url
                ),
                "OPERADORES_PLATAFORMA": operadores,
            },

        ), patch.object(

            st,

            "user",

            usuario if usuario is not None else operador_logado(),

        ), patch.object(

            banco,

            "criar_engine_banco",

            return_value=self.engine,

        ):

            tela = AppTest.from_file(

                str(
                    Path(pac.__file__)
                ),

                default_timeout=30,
            )

            tela.run()

        return tela

    def verificar_ausencia_excecoes(
        self,
        tela,
    ):

        erros = [

            str(item.value)

            for item in tela.exception
        ]

        self.assertEqual(

            erros,

            [],

            (
                "Erros ao abrir o painel: "
                f"{erros}"
            ),
        )

    def test_sem_login_mostra_apenas_entrada(self):
        self.criar_empresa_teste("Empresa Secreta", "empresa-secreta")
        tela = self.executar_dashboard(usuario=UsuarioSimulado(logado=False))
        self.verificar_ausencia_excecoes(tela)
        self.assertEqual(len(tela.tabs), 0)
        self.assertIn("Entrar com Google", [b.label for b in tela.button])
        self.assertNotIn("Empresa Secreta", str(tela))

    def test_usuario_logado_que_nao_e_operador_e_bloqueado(self):
        self.criar_empresa_teste("Empresa Secreta", "empresa-secreta")
        for usuario in (
            operador_logado(email="intruso@outra.com"),
            operador_logado(verificado=False),
        ):
            with self.subTest(usuario=dict(usuario)):
                tela = self.executar_dashboard(usuario=usuario)
                self.verificar_ausencia_excecoes(tela)
                self.assertEqual(len(tela.tabs), 0)
                self.assertEqual([e.value for e in tela.error], ["Acesso não autorizado."])
                self.assertNotIn("Empresa Secreta", str(tela))

    def test_sem_operadores_configurados_ninguem_entra(self):
        tela = self.executar_dashboard(operadores="")
        self.verificar_ausencia_excecoes(tela)
        self.assertEqual(len(tela.tabs), 0)
        self.assertEqual(len(tela.error), 1)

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

        self.criar_empresa_teste(
            nome="Empresa B",
            slug="empresa-b",
        )

        self.criar_empresa_teste(
            nome="Empresa A",
            slug="empresa-a",
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            empresas = (
                pac.listar_empresas(
                    sessao
                )
            )

            nomes = [
                empresa.nome
                for empresa in empresas
            ]

        self.assertEqual(
            len(empresas),
            2,
        )

        self.assertEqual(
            nomes,
            [
                "Empresa A",
                "Empresa B",
            ],
        )

    def test_dashboard_abre(self):

        tela = self.executar_dashboard()

        self.verificar_ausencia_excecoes(
            tela
        )

        self.assertEqual(

            tela.title[0].value,

            "🏢 Administração Corporativa",
        )

    def test_dashboard_mostra_abas(self):

        tela = self.executar_dashboard()

        self.verificar_ausencia_excecoes(
            tela
        )

        self.assertEqual(

            len(tela.tabs),

            len(ABAS_ESPERADAS),
        )

        self.assertEqual(

            [
                aba.label
                for aba in tela.tabs
            ],

            list(ABAS_ESPERADAS),
        )

    def test_dashboard_possui_aba_metricas(self):

        tela = self.executar_dashboard()

        self.verificar_ausencia_excecoes(
            tela
        )

        abas = [

            aba.label

            for aba in tela.tabs
        ]

        self.assertIn(
            "Métricas e Indicadores",
            abas,
        )

        self.assertEqual(
            abas.count(
                "Métricas e Indicadores"
            ),
            1,
        )

    def test_dashboard_metricas_sem_empresa(self):

        tela = self.executar_dashboard()

        self.verificar_ausencia_excecoes(
            tela
        )

        aba_metricas = next(

            aba

            for aba in tela.tabs

            if aba.label
            == "Métricas e Indicadores"
        )

        mensagens = [

            str(item.value)

            for item in aba_metricas.info
        ]

        self.assertTrue(

            any(

                "Selecione uma empresa"
                in mensagem

                for mensagem in mensagens
            ),

            msg=(
                "A aba de métricas deveria "
                "informar que nenhuma empresa "
                "foi selecionada."
            ),
        )

    def test_dashboard_metricas_com_empresa(self):

        empresa_id = (
            self.criar_empresa_teste()
        )

        tela = self.executar_dashboard()

        self.verificar_ausencia_excecoes(
            tela
        )

        aba_metricas = next(

            aba

            for aba in tela.tabs

            if aba.label
            == "Métricas e Indicadores"
        )

        seletores = [

            item

            for item in aba_metricas.radio

            if item.key
            == f"metricas_secao_{empresa_id}"
        ]

        self.assertEqual(

            len(seletores),

            1,

            msg=(
                "O painel deve possuir "
                "um seletor de indicadores "
                "para a empresa selecionada."
            ),
        )

        seletor = seletores[0]

        self.assertEqual(

            list(seletor.options),

            list(
                SECOES_METRICAS_ESPERADAS
            ),
        )

        self.assertEqual(

            seletor.value,

            "Visão geral",
        )

        filtros_periodo = [

            item

            for item in aba_metricas.selectbox

            if item.key
            == f"metricas_periodo_{empresa_id}"
        ]

        self.assertEqual(

            len(filtros_periodo),

            1,
        )

        erros = [

            str(item.value)

            for item in aba_metricas.error
        ]

        self.assertEqual(

            erros,

            [],

            msg=(
                "Erros nos indicadores "
                f"da empresa: {erros}"
            ),
        )


if __name__ == "__main__":
    unittest.main()