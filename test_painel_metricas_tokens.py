import unittest

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import banco
import painel_metricas_tokens as pmt
import periodos_metricas as pm
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu

from modelos import Empresa, Usuario

from metricas_modelos_ia import (
    MetricasModeloIA,
    metricas_modelo_para_dicionario,
)

from metricas_utilizacao_ia import (
    MetricasUtilizacaoIA,
    metricas_utilizacao_para_dicionario,
)

from cobertura_tokens_ia import (
    CoberturaCategoriaTokens,
    CoberturaTokensIA,
    cobertura_tokens_para_dicionario,
)


def criar_modelo_teste(
    provedor="gemini",
    modelo="modelo-a",
    chamadas=10,
    sucessos=8,
    erros=2,
    **alteracoes,
):

    dados = {

        "empresa_id": "empresa-teste",

        "provedor": provedor,

        "modelo": modelo,

        "total_chamadas": chamadas,

        "chamadas_sucesso": sucessos,

        "chamadas_erro": erros,

        "chamadas_com_metadados": chamadas,

        "chamadas_sem_metadados": 0,

        "chamadas_com_total_tokens": chamadas,

        "tokens_entrada": chamadas * 100,

        "tokens_saida": chamadas * 20,

        "tokens_total": chamadas * 120,

        "tokens_pensamento": 0,

        "tokens_cache": 0,

        "participacao_chamadas": 100.0,

        "participacao_tokens": 100.0,
    }

    dados.update(alteracoes)

    return metricas_modelo_para_dicionario(
        MetricasModeloIA(**dados)
    )


def criar_dados_teste():

    utilizacao = MetricasUtilizacaoIA(

        empresa_id="empresa-teste",

        total_chamadas=10,

        chamadas_sucesso=8,

        chamadas_erro=2,

        chamadas_com_metadados=10,

        chamadas_sem_metadados=0,

        chamadas_com_total_tokens=10,

        tokens_entrada=1000,

        tokens_saida=200,

        tokens_total=1200,

        tokens_pensamento=0,

        tokens_cache=0,
    )

    categorias = (

        CoberturaCategoriaTokens(
            categoria="tokens_entrada",
            total_chamadas=10,
            chamadas_com_dados=10,
            tokens_conhecidos=1000,
        ),

        CoberturaCategoriaTokens(
            categoria="tokens_saida",
            total_chamadas=10,
            chamadas_com_dados=10,
            tokens_conhecidos=200,
        ),

        CoberturaCategoriaTokens(
            categoria="tokens_total",
            total_chamadas=10,
            chamadas_com_dados=10,
            tokens_conhecidos=1200,
        ),

        CoberturaCategoriaTokens(
            categoria="tokens_pensamento",
            total_chamadas=10,
            chamadas_com_dados=0,
            tokens_conhecidos=0,
        ),

        CoberturaCategoriaTokens(
            categoria="tokens_cache",
            total_chamadas=10,
            chamadas_com_dados=10,
            tokens_conhecidos=0,
        ),
    )

    cobertura = CoberturaTokensIA(

        empresa_id="empresa-teste",

        total_chamadas=10,

        chamadas_com_todas_categorias=0,

        categorias=categorias,
    )

    return {

        "utilizacao": (
            metricas_utilizacao_para_dicionario(
                utilizacao
            )
        ),

        "modelos": [
            criar_modelo_teste()
        ],

        "cobertura": (
            cobertura_tokens_para_dicionario(
                cobertura
            )
        ),
    }


class TestFormatacaoTokens(unittest.TestCase):

    def test_formata_inteiro_zero(self):

        self.assertEqual(
            pmt.formatar_inteiro(0),
            "0",
        )

    def test_formata_inteiro_milhar(self):

        self.assertEqual(
            pmt.formatar_inteiro(1500),
            "1.500",
        )

    def test_formata_inteiro_milhao(self):

        self.assertEqual(
            pmt.formatar_inteiro(1500000),
            "1.500.000",
        )

    def test_formata_decimal(self):

        self.assertEqual(
            pmt.formatar_decimal(1234.56),
            "1.234,56",
        )

    def test_formata_decimal_zero(self):

        self.assertEqual(
            pmt.formatar_decimal(0),
            "0,00",
        )

    def test_formata_decimal_indisponivel(self):

        self.assertEqual(
            pmt.formatar_decimal(None),
            "—",
        )

    def test_formata_percentual(self):

        self.assertEqual(
            pmt.formatar_percentual(95.25),
            "95,25%",
        )

    def test_formata_percentual_zero(self):

        self.assertEqual(
            pmt.formatar_percentual(0),
            "0,00%",
        )

    def test_formata_tokens_conhecidos(self):

        categoria = {
            "possui_dados": True,
            "tokens_conhecidos": 1000,
        }

        self.assertEqual(
            pmt.formatar_tokens_conhecidos(
                categoria
            ),
            "1.000",
        )

    def test_diferencia_zero_de_indisponivel(self):

        categoria = {
            "possui_dados": True,
            "tokens_conhecidos": 0,
        }

        self.assertEqual(
            pmt.formatar_tokens_conhecidos(
                categoria
            ),
            "0",
        )

    def test_tokens_desconhecidos(self):

        categoria = {
            "possui_dados": False,
            "tokens_conhecidos": 0,
        }

        self.assertEqual(
            pmt.formatar_tokens_conhecidos(
                categoria
            ),
            "—",
        )


class TestCategoriasTokens(unittest.TestCase):

    def setUp(self):

        self.dados = criar_dados_teste()

        self.cobertura = self.dados["cobertura"]

    def test_obtem_categoria_entrada(self):

        categoria = pmt.obter_categoria(
            self.cobertura,
            "tokens_entrada",
        )

        self.assertEqual(
            categoria["tokens_conhecidos"],
            1000,
        )

    def test_obtem_categoria_saida(self):

        categoria = pmt.obter_categoria(
            self.cobertura,
            "tokens_saida",
        )

        self.assertEqual(
            categoria["tokens_conhecidos"],
            200,
        )

    def test_obtem_categoria_total(self):

        categoria = pmt.obter_categoria(
            self.cobertura,
            "tokens_total",
        )

        self.assertEqual(
            categoria["tokens_conhecidos"],
            1200,
        )

    def test_obtem_categoria_pensamento(self):

        categoria = pmt.obter_categoria(
            self.cobertura,
            "tokens_pensamento",
        )

        self.assertFalse(
            categoria["possui_dados"]
        )

    def test_obtem_categoria_cache(self):

        categoria = pmt.obter_categoria(
            self.cobertura,
            "tokens_cache",
        )

        self.assertTrue(
            categoria["possui_dados"]
        )

        self.assertEqual(
            categoria["tokens_conhecidos"],
            0,
        )

    def test_rejeita_categoria_inexistente(self):

        with self.assertRaises(ValueError):

            pmt.obter_categoria(
                self.cobertura,
                "categoria-inexistente",
            )


class TestFiltrosModelos(unittest.TestCase):

    def setUp(self):

        self.modelos = [

            criar_modelo_teste(
                provedor="gemini",
                modelo="modelo-a",
            ),

            criar_modelo_teste(
                provedor="gemini",
                modelo="modelo-b",
            ),

            criar_modelo_teste(
                provedor="outro-provedor",
                modelo="modelo-a",
            ),
        ]

    def test_sem_filtros(self):

        self.assertEqual(
            pmt.filtrar_modelos(self.modelos),
            self.modelos,
        )

    def test_filtra_provedor(self):

        resultado = pmt.filtrar_modelos(
            self.modelos,
            provedor="gemini",
        )

        self.assertEqual(len(resultado), 2)

        self.assertTrue(
            all(
                item["provedor"] == "gemini"
                for item in resultado
            )
        )

    def test_filtra_modelo(self):

        resultado = pmt.filtrar_modelos(
            self.modelos,
            modelo="modelo-a",
        )

        self.assertEqual(
            len(resultado),
            2,
        )

    def test_combina_provedor_e_modelo(self):

        resultado = pmt.filtrar_modelos(
            self.modelos,
            provedor="gemini",
            modelo="modelo-b",
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0]["modelo"],
            "modelo-b",
        )

    def test_filtro_sem_resultados(self):

        resultado = pmt.filtrar_modelos(
            self.modelos,
            provedor="inexistente",
        )

        self.assertEqual(resultado, [])

    def test_filtro_preserva_dados_originais(self):

        original = deepcopy(self.modelos)

        pmt.filtrar_modelos(
            self.modelos,
            provedor="gemini",
        )

        self.assertEqual(
            self.modelos,
            original,
        )

    def test_modelos_vazios(self):

        self.assertEqual(
            pmt.filtrar_modelos([]),
            [],
        )


class TestRankingModelos(unittest.TestCase):

    def setUp(self):

        self.modelos = [

            criar_modelo_teste(
                modelo="modelo-a",
                chamadas=10,
                sucessos=10,
                erros=0,
            ),

            criar_modelo_teste(
                modelo="modelo-b",
                chamadas=50,
                sucessos=50,
                erros=0,
            ),

            criar_modelo_teste(
                modelo="modelo-c",
                chamadas=25,
                sucessos=25,
                erros=0,
            ),

            criar_modelo_teste(
                modelo="modelo-d",
                chamadas=0,
                sucessos=0,
                erros=0,
            ),
        ]

    def test_ordena_por_quantidade_de_chamadas(self):

        resultado = pmt.ordenar_modelos(
            self.modelos
        )

        self.assertEqual(

            [
                item["total_chamadas"]
                for item in resultado
            ],

            [50, 25, 10, 0],
        )

    def test_ranking_exclui_modelos_sem_chamadas(self):

        resultado = pmt.gerar_ranking_modelos(
            self.modelos
        )

        self.assertEqual(
            len(resultado),
            3,
        )

    def test_primeiro_modelo_do_ranking(self):

        resultado = pmt.gerar_ranking_modelos(
            self.modelos
        )

        self.assertEqual(
            resultado[0]["modelo"],
            "modelo-b",
        )

    def test_limite_personalizado(self):

        resultado = pmt.gerar_ranking_modelos(
            self.modelos,
            limite=2,
        )

        self.assertEqual(
            len(resultado),
            2,
        )

    def test_limite_padrao_dez_modelos(self):

        modelos = [

            criar_modelo_teste(
                modelo=f"modelo-{indice}",
                chamadas=indice + 1,
                sucessos=indice + 1,
                erros=0,
            )

            for indice in range(20)
        ]

        resultado = pmt.gerar_ranking_modelos(
            modelos
        )

        self.assertEqual(
            len(resultado),
            10,
        )

        self.assertEqual(
            resultado[0]["total_chamadas"],
            20,
        )

    def test_desempate_por_provedor(self):

        modelos = [

            criar_modelo_teste(
                provedor="provedor-b"
            ),

            criar_modelo_teste(
                provedor="provedor-a"
            ),
        ]

        resultado = pmt.ordenar_modelos(
            modelos
        )

        self.assertEqual(
            resultado[0]["provedor"],
            "provedor-a",
        )

    def test_desempate_por_modelo(self):

        modelos = [

            criar_modelo_teste(
                modelo="modelo-b"
            ),

            criar_modelo_teste(
                modelo="modelo-a"
            ),
        ]

        resultado = pmt.ordenar_modelos(
            modelos
        )

        self.assertEqual(
            resultado[0]["modelo"],
            "modelo-a",
        )

    def test_ranking_vazio(self):

        self.assertEqual(
            pmt.gerar_ranking_modelos([]),
            [],
        )

    def test_rejeita_limites_invalidos(self):

        for limite in (
            0,
            -1,
            True,
            None,
            2.5,
            "10",
        ):

            with self.subTest(limite=limite):

                with self.assertRaises(ValueError):

                    pmt.gerar_ranking_modelos(
                        self.modelos,
                        limite=limite,
                    )

    def test_preserva_ordem_original(self):

        original = deepcopy(self.modelos)

        pmt.gerar_ranking_modelos(
            self.modelos
        )

        self.assertEqual(
            self.modelos,
            original,
        )


class TestResumoModelos(unittest.TestCase):

    def setUp(self):

        self.modelos = [

            criar_modelo_teste(
                modelo="modelo-a",
                chamadas=10,
                sucessos=8,
                erros=2,
            ),

            criar_modelo_teste(
                modelo="modelo-b",
                chamadas=20,
                sucessos=18,
                erros=2,
            ),
        ]

    def test_total_chamadas(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["total_chamadas"],
            30,
        )

    def test_total_sucessos(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["chamadas_sucesso"],
            26,
        )

    def test_total_erros(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["chamadas_erro"],
            4,
        )

    def test_total_tokens_entrada(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["tokens_entrada"],
            3000,
        )

    def test_total_tokens_saida(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["tokens_saida"],
            600,
        )

    def test_total_tokens_conhecidos(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["tokens_total"],
            3600,
        )

    def test_media_tokens(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["media_tokens_por_chamada"],
            120.0,
        )

    def test_media_ponderada_pelas_chamadas(self):

        modelos = [

            criar_modelo_teste(
                chamadas=10,
                sucessos=10,
                erros=0,
                tokens_total=1000,
            ),

            criar_modelo_teste(
                modelo="modelo-b",
                chamadas=30,
                sucessos=30,
                erros=0,
                tokens_total=6000,
            ),
        ]

        resumo = pmt.resumir_modelos(
            modelos
        )

        self.assertEqual(
            resumo["media_tokens_por_chamada"],
            175.0,
        )

    def test_media_ignora_totais_desconhecidos(self):

        modelos = [

            criar_modelo_teste(
                chamadas_com_total_tokens=5,
                tokens_total=1000,
            ),

            criar_modelo_teste(
                modelo="modelo-b",
                chamadas_com_total_tokens=0,
                tokens_total=0,
            ),
        ]

        resumo = pmt.resumir_modelos(
            modelos
        )

        self.assertEqual(
            resumo["media_tokens_por_chamada"],
            200.0,
        )

    def test_taxa_sucesso(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertAlmostEqual(
            resumo["taxa_sucesso"],
            86.67,
            places=2,
        )

    def test_taxa_erros(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertAlmostEqual(
            resumo["taxa_erros"],
            13.33,
            places=2,
        )

    def test_total_modelos(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["total_modelos"],
            2,
        )

    def test_total_provedores(self):

        resumo = pmt.resumir_modelos(
            self.modelos
        )

        self.assertEqual(
            resumo["total_provedores"],
            1,
        )

    def test_mesmo_modelo_em_provedores_distintos(self):

        modelos = [

            criar_modelo_teste(
                provedor="provedor-a",
                modelo="modelo-a",
            ),

            criar_modelo_teste(
                provedor="provedor-b",
                modelo="modelo-a",
            ),
        ]

        resumo = pmt.resumir_modelos(
            modelos
        )

        self.assertEqual(
            resumo["total_modelos"],
            2,
        )

        self.assertEqual(
            resumo["total_provedores"],
            2,
        )

    def test_cobertura_total_tokens(self):

        modelos = [

            criar_modelo_teste(
                chamadas_com_total_tokens=5,
                tokens_total=600,
            )
        ]

        resumo = pmt.resumir_modelos(
            modelos
        )

        self.assertEqual(
            resumo["cobertura_total_tokens"],
            50.0,
        )

    def test_cobertura_algum_metadado(self):

        modelos = [

            criar_modelo_teste(
                chamadas_com_metadados=8,
                chamadas_sem_metadados=2,
                chamadas_com_total_tokens=8,
            )
        ]

        resumo = pmt.resumir_modelos(
            modelos
        )

        self.assertEqual(
            resumo["cobertura_metadados"],
            80.0,
        )

    def test_resumo_sem_modelos(self):

        resumo = pmt.resumir_modelos([])

        self.assertEqual(
            resumo["total_chamadas"],
            0,
        )

        self.assertEqual(
            resumo["total_modelos"],
            0,
        )

        self.assertIsNone(
            resumo["media_tokens_por_chamada"]
        )

    def test_resumo_sem_total_tokens(self):

        modelos = [

            criar_modelo_teste(
                chamadas_com_total_tokens=0,
                tokens_total=0,
            )
        ]

        resumo = pmt.resumir_modelos(
            modelos
        )

        self.assertIsNone(
            resumo["media_tokens_por_chamada"]
        )


class TestTabelasTokens(unittest.TestCase):

    def setUp(self):

        self.dados = criar_dados_teste()

    def test_tabela_cobertura_possui_cinco_categorias(self):

        tabela = pmt.gerar_tabela_cobertura(
            self.dados["cobertura"]
        )

        self.assertEqual(
            len(tabela),
            5,
        )

    def test_tabela_cobertura_preserva_desconhecido(self):

        tabela = pmt.gerar_tabela_cobertura(
            self.dados["cobertura"]
        )

        pensamento = next(

            item

            for item in tabela

            if item["Categoria"] == "Pensamento"
        )

        self.assertIsNone(
            pensamento["Tokens conhecidos"]
        )

        self.assertEqual(
            pensamento["Situação"],
            "Indisponível",
        )

    def test_tabela_cobertura_preserva_zero_conhecido(self):

        tabela = pmt.gerar_tabela_cobertura(
            self.dados["cobertura"]
        )

        cache = next(

            item

            for item in tabela

            if item["Categoria"] == "Cache"
        )

        self.assertEqual(
            cache["Tokens conhecidos"],
            0,
        )

        self.assertEqual(
            cache["Situação"],
            "Completa",
        )

    def test_tabela_cobertura_sem_chamadas(self):

        categoria = CoberturaCategoriaTokens(
            categoria="tokens_total"
        )

        cobertura = CoberturaTokensIA(
            empresa_id="empresa-teste",
            categorias=(categoria,),
        )

        tabela = pmt.gerar_tabela_cobertura(
            cobertura_tokens_para_dicionario(
                cobertura
            )
        )

        self.assertIsNone(
            tabela[0]["Cobertura (%)"]
        )

        self.assertEqual(
            tabela[0]["Situação"],
            "Sem chamadas",
        )

    def test_tabela_modelos(self):

        tabela = pmt.gerar_tabela_modelos(
            self.dados["modelos"]
        )

        self.assertEqual(
            tabela[0]["Modelo"],
            "modelo-a",
        )

        self.assertEqual(
            tabela[0]["Chamadas"],
            10,
        )

        self.assertEqual(
            tabela[0]["Total de tokens conhecidos"],
            1200,
        )

    def test_tabela_preserva_total_desconhecido(self):

        modelos = [

            criar_modelo_teste(
                chamadas_com_total_tokens=0,
                tokens_total=0,
            )
        ]

        tabela = pmt.gerar_tabela_modelos(
            modelos
        )

        self.assertIsNone(
            tabela[0]["Total de tokens conhecidos"]
        )

        self.assertIsNone(
            tabela[0]["Média de tokens por chamada"]
        )

    def test_tabela_preserva_total_zero_conhecido(self):

        modelos = [

            criar_modelo_teste(
                chamadas_com_total_tokens=10,
                tokens_total=0,
            )
        ]

        tabela = pmt.gerar_tabela_modelos(
            modelos
        )

        self.assertEqual(
            tabela[0]["Total de tokens conhecidos"],
            0,
        )

    def test_preserva_participacao_original(self):

        modelos = [

            criar_modelo_teste(
                participacao_chamadas=25.0,
                participacao_tokens=30.0,
            )
        ]

        tabela = pmt.gerar_tabela_modelos(
            modelos
        )

        self.assertEqual(

            tabela[0][
                "Participação nas chamadas da empresa (%)"
            ],

            25.0,
        )

        self.assertEqual(

            tabela[0][
                "Participação nos tokens conhecidos (%)"
            ],

            30.0,
        )

    def test_tabela_modelos_vazia(self):

        self.assertEqual(
            pmt.gerar_tabela_modelos([]),
            [],
        )

    def test_tabela_nao_exibe_ids_internos(self):

        tabela = pmt.gerar_tabela_modelos(
            self.dados["modelos"]
        )

        self.assertNotIn(
            "empresa_id",
            tabela[0],
        )

        self.assertNotIn(
            "usuario_id",
            tabela[0],
        )


class TestConsistenciaTokens(unittest.TestCase):

    def setUp(self):

        self.dados = criar_dados_teste()

    def test_dados_consistentes(self):

        self.assertTrue(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_divergencia_total_chamadas(self):

        self.dados["cobertura"][
            "total_chamadas"
        ] = 99

        self.assertFalse(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_divergencia_chamadas_modelos(self):

        self.dados["modelos"][0][
            "total_chamadas"
        ] = 99

        self.assertFalse(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_divergencia_tokens_modelos(self):

        self.dados["modelos"][0][
            "tokens_total"
        ] = 9999

        self.assertFalse(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_divergencia_chamadas_sucesso(self):

        self.dados["modelos"][0][
            "chamadas_sucesso"
        ] = 99

        self.assertFalse(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_divergencia_chamadas_erro(self):

        self.dados["modelos"][0][
            "chamadas_erro"
        ] = 99

        self.assertFalse(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_divergencia_cobertura_categoria(self):

        categoria = pmt.obter_categoria(
            self.dados["cobertura"],
            "tokens_entrada",
        )

        categoria["tokens_conhecidos"] = 9999

        self.assertFalse(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_divergencia_quantidade_totais_conhecidos(self):

        categoria = pmt.obter_categoria(
            self.dados["cobertura"],
            "tokens_total",
        )

        categoria["chamadas_com_dados"] = 5

        self.assertFalse(
            pmt.verificar_consistencia_tokens(
                self.dados
            )
        )

    def test_verificacao_nao_modifica_dados(self):

        original = deepcopy(self.dados)

        pmt.verificar_consistencia_tokens(
            self.dados
        )

        self.assertEqual(
            self.dados,
            original,
        )


class TestRenderizacaoTokens(unittest.TestCase):

    def setUp(self):

        self.fabrica = MagicMock()

        self.empresa_id = "empresa-teste"

        self.periodo = pm.resolver_periodo(
            "todo_historico"
        )

        self.dados = criar_dados_teste()

    def preparar_streamlit(self, streamlit):

        streamlit.columns.side_effect = (

            lambda quantidade: tuple(

                MagicMock()

                for _ in range(quantidade)
            )
        )

    def test_renderiza_resumo_consumo(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            self.preparar_streamlit(
                streamlit
            )

            pmt.renderizar_resumo_consumo(

                self.dados["utilizacao"],

                self.dados["cobertura"],
            )

            self.assertEqual(
                streamlit.columns.call_count,
                2,
            )

            streamlit.error.assert_not_called()

    def test_grafico_exclui_total_e_desconhecidos(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            pmt.renderizar_grafico_tokens(
                self.dados["cobertura"]
            )

            streamlit.bar_chart.assert_called_once()

            tabela = (
                streamlit.bar_chart.call_args.args[0]
            )

            categorias = set(
                tabela["Categoria"].tolist()
            )

            self.assertEqual(
                categorias,
                {"Entrada", "Saída", "Cache"},
            )

    def test_grafico_preserva_cache_zero(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            pmt.renderizar_grafico_tokens(
                self.dados["cobertura"]
            )

            tabela = (
                streamlit.bar_chart.call_args.args[0]
            )

            cache = tabela.loc[
                tabela["Categoria"] == "Cache",
                "Tokens",
            ].iloc[0]

            self.assertEqual(cache, 0)

    def test_grafico_sem_dados(self):

        cobertura = {
            "categorias": []
        }

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            pmt.renderizar_grafico_tokens(
                cobertura
            )

            streamlit.info.assert_called_once()

            streamlit.bar_chart.assert_not_called()

    def test_renderiza_cobertura_metadados(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            self.preparar_streamlit(
                streamlit
            )

            pmt.renderizar_cobertura_metadados(

                self.dados["utilizacao"],

                self.dados["cobertura"],
            )

            self.assertEqual(
                streamlit.progress.call_count,
                5,
            )

            streamlit.dataframe.assert_called_once()

    def test_cobertura_incompleta_exibe_aviso(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            self.preparar_streamlit(
                streamlit
            )

            pmt.renderizar_cobertura_metadados(

                self.dados["utilizacao"],

                self.dados["cobertura"],
            )

            streamlit.warning.assert_called_once()

    def test_renderiza_ranking_modelos(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            pmt.renderizar_ranking_modelos(
                self.dados["modelos"]
            )

            streamlit.bar_chart.assert_called_once()

    def test_ranking_sem_modelos(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            pmt.renderizar_ranking_modelos([])

            streamlit.info.assert_called_once()

            streamlit.bar_chart.assert_not_called()

    def test_filtros_modelos(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            self.preparar_streamlit(
                streamlit
            )

            streamlit.selectbox.side_effect = (
                "gemini",
                "modelo-a",
            )

            resultado = (
                pmt.renderizar_filtros_modelos(
                    self.dados["modelos"],
                    empresa_id=self.empresa_id,
                )
            )

            self.assertEqual(
                resultado,
                ("gemini", "modelo-a"),
            )

    def test_detalhes_sem_modelos(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            pmt.renderizar_detalhes_modelos(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,

                modelos=[],

                cobertura_geral=self.dados["cobertura"],
            )

            streamlit.info.assert_called_once()

            streamlit.selectbox.assert_not_called()

    def test_detalhes_sem_filtros_reutilizam_cobertura(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit, patch.object(
            pmt,
            "renderizar_filtros_modelos",
            return_value=(None, None),
        ), patch.object(
            pmt,
            "carregar_cobertura_filtrada",
        ) as carregar, patch.object(
            pmt,
            "renderizar_resumo_consumo",
        ), patch.object(
            pmt,
            "renderizar_cobertura_metadados",
        ):

            self.preparar_streamlit(
                streamlit
            )

            pmt.renderizar_detalhes_modelos(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,

                modelos=self.dados["modelos"],

                cobertura_geral=self.dados["cobertura"],
            )

            carregar.assert_not_called()

            streamlit.dataframe.assert_called_once()

    def test_detalhes_carregam_cobertura_filtrada(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit, patch.object(
            pmt,
            "renderizar_filtros_modelos",
            return_value=("gemini", "modelo-a"),
        ), patch.object(
            pmt,
            "carregar_cobertura_filtrada",
            return_value=self.dados["cobertura"],
        ) as carregar, patch.object(
            pmt,
            "renderizar_resumo_consumo",
        ), patch.object(
            pmt,
            "renderizar_cobertura_metadados",
        ):

            self.preparar_streamlit(
                streamlit
            )

            pmt.renderizar_detalhes_modelos(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,

                modelos=self.dados["modelos"],

                cobertura_geral=self.dados["cobertura"],
            )

            carregar.assert_called_once_with(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,

                provedor="gemini",

                modelo="modelo-a",
            )

    def test_detalhes_detectam_divergencia(self):

        cobertura = deepcopy(
            self.dados["cobertura"]
        )

        cobertura["total_chamadas"] = 99

        with patch.object(
            pmt,
            "st",
        ) as streamlit, patch.object(
            pmt,
            "renderizar_filtros_modelos",
            return_value=("gemini", None),
        ), patch.object(
            pmt,
            "carregar_cobertura_filtrada",
            return_value=cobertura,
        ):

            self.preparar_streamlit(
                streamlit
            )

            pmt.renderizar_detalhes_modelos(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,

                modelos=self.dados["modelos"],

                cobertura_geral=self.dados["cobertura"],
            )

            streamlit.warning.assert_called_once()

            streamlit.dataframe.assert_not_called()

    def test_painel_completo(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit, patch.object(
            pmt,
            "carregar_metricas_tokens",
            return_value=self.dados,
        ), patch.object(
            pmt,
            "renderizar_resumo_consumo",
        ) as resumo, patch.object(
            pmt,
            "renderizar_grafico_tokens",
        ) as grafico, patch.object(
            pmt,
            "renderizar_cobertura_metadados",
        ) as cobertura, patch.object(
            pmt,
            "renderizar_ranking_modelos",
        ) as ranking, patch.object(
            pmt,
            "renderizar_detalhes_modelos",
        ) as detalhes:

            pmt.renderizar_metricas_tokens(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,
            )

            resumo.assert_called_once()

            grafico.assert_called_once()

            cobertura.assert_called_once()

            ranking.assert_called_once()

            detalhes.assert_called_once()

            streamlit.error.assert_not_called()

    def test_painel_interrompe_dados_inconsistentes(self):

        self.dados["utilizacao"][
            "total_chamadas"
        ] = 9999

        with patch.object(
            pmt,
            "st",
        ) as streamlit, patch.object(
            pmt,
            "carregar_metricas_tokens",
            return_value=self.dados,
        ), patch.object(
            pmt,
            "renderizar_resumo_consumo",
        ) as resumo:

            pmt.renderizar_metricas_tokens(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,
            )

            streamlit.warning.assert_called_once()

            resumo.assert_not_called()

    def test_painel_trata_falhas_sem_expor_dados(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit, patch.object(
            pmt,
            "carregar_metricas_tokens",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ):

            pmt.renderizar_metricas_tokens(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,
            )

            streamlit.error.assert_called_once()

            mensagem = (
                streamlit.error.call_args.args[0]
            )

            self.assertNotIn(
                "Informacao interna sensivel",
                mensagem,
            )


class TestIntegracaoPainelTokens(unittest.TestCase):

    def setUp(self):

        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(
            self.engine
        )

        self.fabrica = banco.criar_fabrica_sessoes(
            self.engine
        )

        self.empresa_id = self.criar_empresa(
            "Empresa Teste",
            "empresa-teste",
        )

        self.outra_empresa_id = self.criar_empresa(
            "Outra Empresa",
            "outra-empresa",
        )

        self.usuario_id = self.criar_usuario(
            self.empresa_id,
            "maria@empresa.com",
        )

        self.outro_usuario_id = self.criar_usuario(
            self.outra_empresa_id,
            "carlos@outraempresa.com",
        )

        self.periodo = pm.resolver_periodo(
            "todo_historico"
        )

        self.referencia = datetime(
            2026, 11, 27, 15, 0,
            tzinfo=timezone.utc,
        )

        self.chamada = mi.RegistroChamadaIA(

            provedor="gemini",

            modelo="gemini-3.5-flash-lite",

            sucesso=True,

            duracao_ms=2597.827,

            consumo=mi.ConsumoTokens(

                tokens_entrada=779,

                tokens_saida=109,

                tokens_total=888,
            ),
        )

    def tearDown(self):

        self.engine.dispose()

    def criar_empresa(self, nome, slug):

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

    def criar_usuario(
        self,
        empresa_id,
        email,
    ):

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            usuario = Usuario(

                empresa_id=empresa_id,

                nome="Usuario Teste",

                email=email,

                perfil="colaborador",
            )

            sessao.add(usuario)

            sessao.flush()

            return usuario.id

    def registrar(
        self,
        chamada=None,
        empresa_id=None,
        usuario_id=None,
    ):

        if chamada is None:

            chamada = self.chamada

        if empresa_id is None:

            empresa_id = self.empresa_id

        if usuario_id is None:

            usuario_id = self.usuario_id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = pu.registrar_utilizacao_ia(

                sessao,

                empresa_id=empresa_id,

                usuario_id=usuario_id,

                chamada=chamada,
            )

            registro.criado_em_utc = (
                self.referencia
            )

            sessao.flush()

    def carregar_dados(self, **alteracoes):

        argumentos = {

            "empresa_id": self.empresa_id,

            "periodo": self.periodo,
        }

        argumentos.update(alteracoes)

        return pmt.carregar_metricas_tokens(

            self.fabrica,

            **argumentos,
        )

    def test_empresa_sem_chamadas(self):

        dados = self.carregar_dados()

        self.assertEqual(
            dados["utilizacao"]["total_chamadas"],
            0,
        )

        self.assertEqual(
            dados["modelos"],
            [],
        )

        self.assertTrue(
            pmt.verificar_consistencia_tokens(
                dados
            )
        )

    def test_carrega_chamada_do_banco(self):

        self.registrar()

        dados = self.carregar_dados()

        self.assertEqual(
            dados["utilizacao"]["total_chamadas"],
            1,
        )

        self.assertEqual(
            dados["utilizacao"]["tokens_total"],
            888,
        )

    def test_reproduz_primeira_chamada_monitorada(self):

        self.registrar()

        dados = self.carregar_dados()

        utilizacao = dados["utilizacao"]

        self.assertEqual(
            utilizacao["tokens_entrada"],
            779,
        )

        self.assertEqual(
            utilizacao["tokens_saida"],
            109,
        )

        self.assertEqual(
            utilizacao["tokens_total"],
            888,
        )

        self.assertEqual(
            utilizacao["media_tokens_por_chamada"],
            888.0,
        )

        self.assertEqual(
            utilizacao["taxa_sucesso"],
            100.0,
        )

    def test_preserva_metadados_ausentes(self):

        self.registrar()

        dados = self.carregar_dados()

        pensamento = pmt.obter_categoria(
            dados["cobertura"],
            "tokens_pensamento",
        )

        cache = pmt.obter_categoria(
            dados["cobertura"],
            "tokens_cache",
        )

        self.assertFalse(
            pensamento["possui_dados"]
        )

        self.assertFalse(
            cache["possui_dados"]
        )

    def test_preserva_zero_efetivamente_informado(self):

        chamada = replace(

            self.chamada,

            consumo=replace(

                self.chamada.consumo,

                tokens_pensamento=0,

                tokens_cache=0,
            ),
        )

        self.registrar(chamada)

        dados = self.carregar_dados()

        cache = pmt.obter_categoria(
            dados["cobertura"],
            "tokens_cache",
        )

        self.assertTrue(
            cache["possui_dados"]
        )

        self.assertEqual(
            cache["tokens_conhecidos"],
            0,
        )

        self.assertEqual(
            dados["cobertura"]["cobertura_integral"],
            100.0,
        )

    def test_consolida_multiplas_chamadas(self):

        for _ in range(5):

            self.registrar()

        dados = self.carregar_dados()

        self.assertEqual(
            dados["utilizacao"]["total_chamadas"],
            5,
        )

        self.assertEqual(
            dados["utilizacao"]["tokens_total"],
            4440,
        )

        self.assertTrue(
            pmt.verificar_consistencia_tokens(
                dados
            )
        )

    def test_consolida_multiplos_modelos(self):

        self.registrar()

        self.registrar(

            replace(

                self.chamada,

                modelo="modelo-b",
            )
        )

        dados = self.carregar_dados()

        self.assertEqual(
            len(dados["modelos"]),
            2,
        )

        self.assertTrue(
            pmt.verificar_consistencia_tokens(
                dados
            )
        )

    def test_isolamento_entre_empresas(self):

        self.registrar()

        self.registrar(

            empresa_id=self.outra_empresa_id,

            usuario_id=self.outro_usuario_id,
        )

        dados = self.carregar_dados()

        self.assertEqual(
            dados["utilizacao"]["total_chamadas"],
            1,
        )

        self.assertEqual(
            dados["utilizacao"]["tokens_total"],
            888,
        )

    def test_respeita_filtro_periodo(self):

        self.registrar()

        periodo = pm.resolver_periodo(

            "ontem",

            referencia=self.referencia,
        )

        dados = self.carregar_dados(
            periodo=periodo
        )

        self.assertEqual(
            dados["utilizacao"]["total_chamadas"],
            0,
        )

    def test_cobertura_filtrada_por_modelo(self):

        self.registrar()

        self.registrar(

            replace(

                self.chamada,

                modelo="modelo-b",
            )
        )

        cobertura = pmt.carregar_cobertura_filtrada(

            self.fabrica,

            empresa_id=self.empresa_id,

            periodo=self.periodo,

            provedor="gemini",

            modelo="modelo-b",
        )

        self.assertEqual(
            cobertura["total_chamadas"],
            1,
        )

        self.assertEqual(
            cobertura["modelo"],
            "modelo-b",
        )

    def test_cobertura_filtrada_por_provedor(self):

        self.registrar()

        self.registrar(

            replace(

                self.chamada,

                provedor="outro-provedor",
            )
        )

        cobertura = pmt.carregar_cobertura_filtrada(

            self.fabrica,

            empresa_id=self.empresa_id,

            periodo=self.periodo,

            provedor="outro-provedor",
        )

        self.assertEqual(
            cobertura["total_chamadas"],
            1,
        )

    def test_cobertura_sem_modelo_correspondente(self):

        self.registrar()

        cobertura = pmt.carregar_cobertura_filtrada(

            self.fabrica,

            empresa_id=self.empresa_id,

            periodo=self.periodo,

            modelo="inexistente",
        )

        self.assertEqual(
            cobertura["total_chamadas"],
            0,
        )

    def test_rejeita_empresa_inexistente(self):

        with self.assertRaises(ValueError):

            self.carregar_dados(
                empresa_id="empresa-inexistente"
            )

    def test_renderiza_painel_com_dados_do_banco(self):

        self.registrar()

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            streamlit.columns.side_effect = (

                lambda quantidade: tuple(

                    MagicMock()

                    for _ in range(quantidade)
                )
            )

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            pmt.renderizar_metricas_tokens(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,
            )

            streamlit.error.assert_not_called()

            self.assertTrue(
                streamlit.dataframe.called
            )

    def test_renderiza_empresa_sem_consumo(self):

        with patch.object(
            pmt,
            "st",
        ) as streamlit:

            streamlit.columns.side_effect = (

                lambda quantidade: tuple(

                    MagicMock()

                    for _ in range(quantidade)
                )
            )

            pmt.renderizar_metricas_tokens(

                self.fabrica,

                empresa_id=self.empresa_id,

                periodo=self.periodo,
            )

            streamlit.error.assert_not_called()

            streamlit.selectbox.assert_not_called()

            streamlit.bar_chart.assert_not_called()


if __name__ == "__main__":
    unittest.main()