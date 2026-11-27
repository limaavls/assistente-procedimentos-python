import unittest

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import banco
import painel_metricas_desempenho as pmd
import metricas_desempenho_ia as md
import periodos_metricas as pm
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu

from modelos import Empresa, Usuario


def criar_metricas_teste(**alteracoes):

    dados = {
        "empresa_id": "empresa-teste",
        "provedor": "gemini",
        "modelo": "modelo-a",
        "meta_ms": 5000.0,
        "total_chamadas": 100,
        "chamadas_sucesso": 90,
        "chamadas_erro": 10,
        "chamadas_duracao_valida": 100,
        "chamadas_duracao_invalida": 0,
        "chamadas_dentro_meta": 95,
        "chamadas_acima_meta": 5,
        "duracao_media_ms": 2500.0,
        "duracao_minima_ms": 500.0,
        "duracao_maxima_ms": 9000.0,
        "p50_ms": 2000.0,
        "p90_ms": 4000.0,
        "p95_ms": 5000.0,
        "p99_ms": 8000.0,
        "duracao_media_sucesso_ms": 2400.0,
        "duracao_media_erro_ms": 3400.0,
    }

    dados.update(alteracoes)

    return md.MetricasDesempenhoIA(**dados)


def preparar_colunas(streamlit):

    colunas = []

    def criar_colunas(quantidade):

        resultado = tuple(
            MagicMock()
            for _ in range(quantidade)
        )

        colunas.extend(resultado)

        return resultado

    streamlit.columns.side_effect = criar_colunas

    return colunas


class TestFormatacaoDesempenho(unittest.TestCase):

    def test_formata_inteiro_zero(self):

        self.assertEqual(
            pmd.formatar_inteiro(0),
            "0",
        )

    def test_formata_inteiro_milhar(self):

        self.assertEqual(
            pmd.formatar_inteiro(1500),
            "1.500",
        )

    def test_formata_inteiro_milhao(self):

        self.assertEqual(
            pmd.formatar_inteiro(1500000),
            "1.500.000",
        )

    def test_formata_percentual(self):

        self.assertEqual(
            pmd.formatar_percentual(95.25),
            "95,25%",
        )

    def test_formata_percentual_zero(self):

        self.assertEqual(
            pmd.formatar_percentual(0),
            "0,00%",
        )

    def test_formata_percentual_cem(self):

        self.assertEqual(
            pmd.formatar_percentual(100),
            "100,00%",
        )

    def test_formata_duracao(self):

        self.assertEqual(
            pmd.formatar_duracao(2500),
            "2,500 s",
        )

    def test_formata_duracao_zero(self):

        self.assertEqual(
            pmd.formatar_duracao(0),
            "0,000 s",
        )

    def test_formata_duracao_indisponivel(self):

        self.assertEqual(
            pmd.formatar_duracao(None),
            "—",
        )

    def test_formata_duracao_menor_que_segundo(self):

        self.assertEqual(
            pmd.formatar_duracao(500),
            "0,500 s",
        )

    def test_formata_primeira_chamada_monitorada(self):

        self.assertEqual(
            pmd.formatar_duracao(2597.827),
            "2,598 s",
        )


class TestFiltrosDesempenho(unittest.TestCase):

    def setUp(self):

        self.empresa_id = "empresa-teste"

        self.modelos = [
            {
                "provedor": "gemini",
                "modelo": "modelo-a",
            },
            {
                "provedor": "gemini",
                "modelo": "modelo-b",
            },
            {
                "provedor": "outro-provedor",
                "modelo": "modelo-c",
            },
        ]

    def selecionar(self, provedor, modelo):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                provedor,
                modelo,
            )

            resultado = (
                pmd.selecionar_filtros_desempenho(
                    self.modelos,
                    empresa_id=self.empresa_id,
                )
            )

            return resultado, streamlit

    def test_sem_filtros(self):

        resultado, _ = self.selecionar(
            None,
            None,
        )

        self.assertEqual(
            resultado,
            (None, None),
        )

    def test_filtro_por_provedor(self):

        resultado, _ = self.selecionar(
            "gemini",
            None,
        )

        self.assertEqual(
            resultado,
            ("gemini", None),
        )

    def test_filtro_por_modelo(self):

        resultado, _ = self.selecionar(
            "gemini",
            "modelo-b",
        )

        self.assertEqual(
            resultado,
            ("gemini", "modelo-b"),
        )

    def test_modelos_respeitam_provedor(self):

        _, streamlit = self.selecionar(
            "gemini",
            None,
        )

        opcoes = (
            streamlit.selectbox
            .call_args_list[1]
            .kwargs["options"]
        )

        self.assertEqual(
            opcoes,
            [None, "modelo-a", "modelo-b"],
        )

    def test_provedores_sem_duplicacao(self):

        _, streamlit = self.selecionar(
            None,
            None,
        )

        opcoes = (
            streamlit.selectbox
            .call_args_list[0]
            .kwargs["options"]
        )

        self.assertEqual(
            opcoes,
            [None, "gemini", "outro-provedor"],
        )

    def test_chaves_incluem_empresa(self):

        _, streamlit = self.selecionar(
            None,
            None,
        )

        for chamada in (
            streamlit.selectbox.call_args_list
        ):

            self.assertIn(
                self.empresa_id,
                chamada.kwargs["key"],
            )

    def test_sem_modelos_disponiveis(self):

        self.modelos = []

        resultado, _ = self.selecionar(
            None,
            None,
        )

        self.assertEqual(
            resultado,
            (None, None),
        )


class TestMetaDesempenho(unittest.TestCase):

    def selecionar(self, valor):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            streamlit.number_input.return_value = (
                valor
            )

            return pmd.selecionar_meta_desempenho(
                "empresa-teste"
            )

    def test_meta_padrao(self):

        self.assertEqual(
            self.selecionar(5.0),
            5000.0,
        )

    def test_meta_personalizada(self):

        self.assertEqual(
            self.selecionar(2.5),
            2500.0,
        )

    def test_meta_minima(self):

        self.assertEqual(
            self.selecionar(0.1),
            100.0,
        )

    def test_meta_maxima(self):

        self.assertEqual(
            self.selecionar(300.0),
            300000.0,
        )

    def test_meta_zero_invalida(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            self.selecionar(0)

    def test_meta_negativa_invalida(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            self.selecionar(-1)

    def test_meta_infinita_invalida(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            self.selecionar(
                float("inf")
            )

    def test_meta_nan_invalida(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            self.selecionar(
                float("nan")
            )

    def test_configuracao_componente_meta(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            streamlit.number_input.return_value = 5.0

            pmd.selecionar_meta_desempenho(
                "empresa-teste"
            )

            argumentos = (
                streamlit.number_input.call_args.kwargs
            )

            self.assertEqual(
                argumentos["min_value"],
                0.1,
            )

            self.assertEqual(
                argumentos["max_value"],
                300.0,
            )

            self.assertEqual(
                argumentos["value"],
                5.0,
            )

            self.assertIn(
                "empresa-teste",
                argumentos["key"],
            )


class TestTabelaPercentis(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

    def test_quatro_percentis(self):

        dados = pmd.gerar_tabela_percentis(
            self.metricas
        )

        self.assertEqual(
            len(dados),
            4,
        )

    def test_ordem_percentis(self):

        dados = pmd.gerar_tabela_percentis(
            self.metricas
        )

        self.assertEqual(
            [
                item["Percentil"]
                for item in dados
            ],
            ["P50", "P90", "P95", "P99"],
        )

    def test_converte_percentis_para_segundos(self):

        dados = pmd.gerar_tabela_percentis(
            self.metricas
        )

        self.assertEqual(
            [
                item["Duração (s)"]
                for item in dados
            ],
            [2.0, 4.0, 5.0, 8.0],
        )

    def test_preserva_milissegundos(self):

        dados = pmd.gerar_tabela_percentis(
            self.metricas
        )

        self.assertEqual(
            dados[2]["Duração (ms)"],
            5000.0,
        )

    def test_percentil_exatamente_na_meta(self):

        dados = pmd.gerar_tabela_percentis(
            self.metricas
        )

        self.assertTrue(
            dados[2]["Dentro da meta"]
        )

    def test_percentil_acima_da_meta(self):

        dados = pmd.gerar_tabela_percentis(
            self.metricas
        )

        self.assertFalse(
            dados[3]["Dentro da meta"]
        )

    def test_percentil_indisponivel(self):

        metricas = md.MetricasDesempenhoIA(
            empresa_id="empresa-teste"
        )

        dados = pmd.gerar_tabela_percentis(
            metricas
        )

        for item in dados:

            self.assertIsNone(
                item["Duração (ms)"]
            )

            self.assertIsNone(
                item["Duração (s)"]
            )

            self.assertIsNone(
                item["Dentro da meta"]
            )

    def test_percentil_zero_conhecido(self):

        metricas = replace(
            self.metricas,
            p50_ms=0.0,
        )

        dados = pmd.gerar_tabela_percentis(
            metricas
        )

        self.assertEqual(
            dados[0]["Duração (s)"],
            0.0,
        )

        self.assertTrue(
            dados[0]["Dentro da meta"]
        )


class TestOrdenacaoDesempenho(unittest.TestCase):

    def setUp(self):

        self.modelos = [
            criar_metricas_teste(
                modelo="modelo-a",
                p95_ms=5000.0,
            ),
            criar_metricas_teste(
                modelo="modelo-b",
                p95_ms=2000.0,
            ),
            criar_metricas_teste(
                modelo="modelo-c",
                p95_ms=3500.0,
            ),
        ]

    def test_ordena_p95_crescente(self):

        resultado = (
            pmd.ordenar_desempenho_modelos(
                self.modelos
            )
        )

        self.assertEqual(
            [
                item.modelo
                for item in resultado
            ],
            ["modelo-b", "modelo-c", "modelo-a"],
        )

    def test_modelo_indisponivel_ao_final(self):

        modelos = [
            criar_metricas_teste(
                modelo="indisponivel",
                p95_ms=None,
            ),
            *self.modelos,
        ]

        resultado = (
            pmd.ordenar_desempenho_modelos(
                modelos
            )
        )

        self.assertEqual(
            resultado[-1].modelo,
            "indisponivel",
        )

    def test_p95_zero_e_valido(self):

        modelos = [
            criar_metricas_teste(
                modelo="zero",
                p95_ms=0.0,
            ),
            *self.modelos,
        ]

        resultado = (
            pmd.ordenar_desempenho_modelos(
                modelos
            )
        )

        self.assertEqual(
            resultado[0].modelo,
            "zero",
        )

    def test_desempate_por_provedor(self):

        modelos = [
            criar_metricas_teste(
                provedor="provedor-b"
            ),
            criar_metricas_teste(
                provedor="provedor-a"
            ),
        ]

        resultado = (
            pmd.ordenar_desempenho_modelos(
                modelos
            )
        )

        self.assertEqual(
            resultado[0].provedor,
            "provedor-a",
        )

    def test_desempate_por_modelo(self):

        modelos = [
            criar_metricas_teste(
                modelo="modelo-b"
            ),
            criar_metricas_teste(
                modelo="modelo-a"
            ),
        ]

        resultado = (
            pmd.ordenar_desempenho_modelos(
                modelos
            )
        )

        self.assertEqual(
            resultado[0].modelo,
            "modelo-a",
        )

    def test_preserva_lista_original(self):

        original = list(self.modelos)

        pmd.ordenar_desempenho_modelos(
            self.modelos
        )

        self.assertEqual(
            self.modelos,
            original,
        )

    def test_lista_vazia(self):

        self.assertEqual(
            pmd.ordenar_desempenho_modelos([]),
            [],
        )


class TestTabelaDesempenhoModelos(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

    def test_tabela_modelo(self):

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [self.metricas]
            )
        )

        self.assertEqual(
            dados[0]["Modelo"],
            "modelo-a",
        )

        self.assertEqual(
            dados[0]["Chamadas"],
            100,
        )

    def test_tabela_tempos_em_segundos(self):

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [self.metricas]
            )
        )

        esperados = {
            "Tempo médio (s)": 2.5,
            "P50 (s)": 2.0,
            "P90 (s)": 4.0,
            "P95 (s)": 5.0,
            "P99 (s)": 8.0,
            "Menor duração (s)": 0.5,
            "Maior duração (s)": 9.0,
        }

        for campo, valor in esperados.items():

            with self.subTest(campo=campo):

                self.assertEqual(
                    dados[0][campo],
                    valor,
                )

    def test_tabela_taxa_sucesso(self):

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [self.metricas]
            )
        )

        self.assertEqual(
            dados[0]["Taxa de sucesso (%)"],
            90.0,
        )

    def test_tabela_cumprimento_meta(self):

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [self.metricas]
            )
        )

        self.assertEqual(
            dados[0]["Dentro da meta (%)"],
            95.0,
        )

    def test_tabela_cobertura_duracao(self):

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [self.metricas]
            )
        )

        self.assertEqual(
            dados[0]["Cobertura de duração (%)"],
            100.0,
        )

    def test_tabela_sem_chamadas(self):

        metricas = md.MetricasDesempenhoIA(
            empresa_id="empresa-teste"
        )

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [metricas]
            )
        )

        campos = (
            "Taxa de sucesso (%)",
            "Tempo médio (s)",
            "P95 (s)",
            "Dentro da meta (%)",
            "Cobertura de duração (%)",
        )

        for campo in campos:

            with self.subTest(campo=campo):

                self.assertIsNone(
                    dados[0][campo]
                )

        self.assertEqual(
            dados[0]["Situação"],
            "Sem chamadas",
        )

    def test_tabela_sem_duracoes_validas(self):

        metricas = md.MetricasDesempenhoIA(
            empresa_id="empresa-teste",
            total_chamadas=10,
            chamadas_sucesso=10,
            chamadas_duracao_invalida=10,
        )

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [metricas]
            )
        )

        self.assertEqual(
            dados[0]["Situação"],
            "Indisponível",
        )

        self.assertIsNone(
            dados[0]["P95 (s)"]
        )

        self.assertIsNone(
            dados[0]["Dentro da meta (%)"]
        )

        self.assertEqual(
            dados[0]["Cobertura de duração (%)"],
            0.0,
        )

    def test_tabela_nao_exibe_ids_internos(self):

        dados = (
            pmd.gerar_tabela_desempenho_modelos(
                [self.metricas]
            )
        )

        self.assertNotIn(
            "empresa_id",
            dados[0],
        )

        self.assertNotIn(
            "usuario_id",
            dados[0],
        )

    def test_tabela_vazia(self):

        self.assertEqual(
            pmd.gerar_tabela_desempenho_modelos([]),
            [],
        )


class TestConsistenciaDesempenho(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

    def verificar(self, modelos, metricas=None):

        return (
            pmd.verificar_consistencia_desempenho_modelos(
                self.metricas
                if metricas is None
                else metricas,
                modelos,
            )
        )

    def test_modelo_consistente(self):

        self.assertTrue(
            self.verificar(
                [self.metricas]
            )
        )

    def test_detecta_divergencia_contadores(self):

        campos = (
            "total_chamadas",
            "chamadas_sucesso",
            "chamadas_erro",
            "chamadas_duracao_valida",
            "chamadas_duracao_invalida",
            "chamadas_dentro_meta",
            "chamadas_acima_meta",
        )

        for campo in campos:

            with self.subTest(campo=campo):

                alterado = replace(
                    self.metricas,
                    **{
                        campo: (
                            getattr(
                                self.metricas,
                                campo,
                            ) + 1
                        )
                    },
                )

                self.assertFalse(
                    self.verificar(
                        [alterado]
                    )
                )

    def test_detecta_empresa_diferente(self):

        alterado = replace(
            self.metricas,
            empresa_id="outra-empresa",
        )

        self.assertFalse(
            self.verificar([alterado])
        )

    def test_detecta_usuario_diferente(self):

        alterado = replace(
            self.metricas,
            usuario_id="outro-usuario",
        )

        self.assertFalse(
            self.verificar([alterado])
        )

    def test_detecta_periodo_diferente(self):

        alterado = replace(
            self.metricas,
            periodo=pm.resolver_periodo(
                "todo_historico"
            ),
        )

        self.assertFalse(
            self.verificar([alterado])
        )

    def test_detecta_meta_diferente(self):

        alterado = replace(
            self.metricas,
            meta_ms=3000.0,
        )

        self.assertFalse(
            self.verificar([alterado])
        )

    def test_detecta_provedor_diferente(self):

        alterado = replace(
            self.metricas,
            provedor="outro-provedor",
        )

        self.assertFalse(
            self.verificar([alterado])
        )

    def test_detecta_modelo_diferente(self):

        alterado = replace(
            self.metricas,
            modelo="outro-modelo",
        )

        self.assertFalse(
            self.verificar([alterado])
        )

    def test_rejeita_modelos_duplicados(self):

        consolidado = replace(
            self.metricas,
            provedor=None,
            modelo=None,
            total_chamadas=200,
            chamadas_sucesso=180,
            chamadas_erro=20,
            chamadas_duracao_valida=200,
            chamadas_dentro_meta=190,
            chamadas_acima_meta=10,
        )

        self.assertFalse(
            self.verificar(
                [
                    self.metricas,
                    self.metricas,
                ],
                metricas=consolidado,
            )
        )

    def test_multiplos_modelos_consistentes(self):

        segundo = replace(
            self.metricas,
            modelo="modelo-b",
        )

        consolidado = replace(
            self.metricas,
            provedor=None,
            modelo=None,
            total_chamadas=200,
            chamadas_sucesso=180,
            chamadas_erro=20,
            chamadas_duracao_valida=200,
            chamadas_dentro_meta=190,
            chamadas_acima_meta=10,
        )

        self.assertTrue(
            self.verificar(
                [
                    self.metricas,
                    segundo,
                ],
                metricas=consolidado,
            )
        )

    def test_percentis_nao_sao_somados(self):

        alterado = replace(
            self.metricas,
            p95_ms=4000.0,
        )

        self.assertTrue(
            self.verificar([alterado])
        )

    def test_consistencia_sem_chamadas(self):

        metricas = md.MetricasDesempenhoIA(
            empresa_id="empresa-teste"
        )

        self.assertTrue(
            self.verificar(
                [],
                metricas=metricas,
            )
        )

    def test_modelos_ausentes_com_chamadas(self):

        self.assertFalse(
            self.verificar([])
        )


class TestRenderizacaoDesempenho(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

        self.fabrica = MagicMock()

        self.empresa_id = "empresa-teste"

        self.periodo = pm.resolver_periodo(
            "todo_historico"
        )

        self.modelos = [
            {
                "provedor": "gemini",
                "modelo": "modelo-a",
            }
        ]

        self.metricas_vazias = (
            md.MetricasDesempenhoIA(
                empresa_id=self.empresa_id
            )
        )

    def test_renderiza_resumo(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_resumo_desempenho(
                self.metricas
            )

            self.assertEqual(
                streamlit.columns.call_count,
                2,
            )

            streamlit.warning.assert_not_called()

    def test_resumo_sem_chamadas(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_resumo_desempenho(
                self.metricas_vazias
            )

            streamlit.info.assert_called_once()

    def test_resumo_sem_duracoes_validas(self):

        metricas = md.MetricasDesempenhoIA(
            empresa_id=self.empresa_id,
            total_chamadas=5,
            chamadas_sucesso=5,
            chamadas_duracao_invalida=5,
        )

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_resumo_desempenho(
                metricas
            )

            streamlit.warning.assert_called_once()

    def test_resumo_com_duracoes_invalidas(self):

        metricas = replace(
            self.metricas,
            total_chamadas=101,
            chamadas_sucesso=91,
            chamadas_duracao_invalida=1,
        )

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_resumo_desempenho(
                metricas
            )

            streamlit.warning.assert_called_once()

    def test_renderiza_percentis(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_percentis(
                self.metricas
            )

            streamlit.bar_chart.assert_called_once()

            streamlit.dataframe.assert_called_once()

    def test_percentis_sem_duracoes(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            pmd.renderizar_percentis(
                self.metricas_vazias
            )

            streamlit.info.assert_called_once()

            streamlit.bar_chart.assert_not_called()

            streamlit.dataframe.assert_not_called()

    def test_percentis_amostra_pequena(self):

        metricas = replace(
            self.metricas,
            chamadas_duracao_valida=10,
        )

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_percentis(
                metricas
            )

            mensagens = [
                chamada.args[0]
                for chamada in
                streamlit.caption.call_args_list
            ]

            self.assertTrue(
                any(
                    "inferior a 100" in mensagem
                    for mensagem in mensagens
                )
            )

    def test_renderiza_cobertura_duracoes(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_cobertura_duracoes(
                self.metricas
            )

            streamlit.progress.assert_called_once()

            self.assertEqual(
                streamlit.progress.call_args.args[0],
                1.0,
            )

    def test_cobertura_sem_chamadas(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_cobertura_duracoes(
                self.metricas_vazias
            )

            streamlit.progress.assert_not_called()

    def test_renderiza_meta(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_meta_desempenho(
                self.metricas
            )

            self.assertEqual(
                streamlit.progress.call_args.args[0],
                0.95,
            )

            streamlit.bar_chart.assert_called_once()

    def test_meta_sem_duracoes_validas(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_meta_desempenho(
                self.metricas_vazias
            )

            streamlit.info.assert_called_once()

            streamlit.progress.assert_not_called()

            streamlit.bar_chart.assert_not_called()

    def test_comparacao_sucesso_erro(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_comparacao_sucesso_erro(
                self.metricas
            )

            tabela = (
                streamlit.bar_chart.call_args.args[0]
            )

            self.assertEqual(
                tabela["Resultado"].tolist(),
                ["Sucesso", "Erro"],
            )

            self.assertEqual(
                tabela["Tempo médio (s)"].tolist(),
                [2.4, 3.4],
            )

    def test_comparacao_sem_erros(self):

        metricas = replace(
            self.metricas,
            duracao_media_erro_ms=None,
        )

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_comparacao_sucesso_erro(
                metricas
            )

            tabela = (
                streamlit.bar_chart.call_args.args[0]
            )

            self.assertEqual(
                tabela["Resultado"].tolist(),
                ["Sucesso"],
            )

    def test_comparacao_sem_duracoes(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmd.renderizar_comparacao_sucesso_erro(
                self.metricas_vazias
            )

            streamlit.info.assert_called_once()

            streamlit.bar_chart.assert_not_called()

    def renderizar_modelos(self, metricas=None):

        pmd.renderizar_desempenho_por_modelo(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
            modelos=self.modelos,
            metricas=(
                self.metricas
                if metricas is None
                else metricas
            ),
        )

    def test_detalhamento_sem_chamadas(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            self.renderizar_modelos(
                self.metricas_vazias
            )

            streamlit.info.assert_called_once()

            streamlit.checkbox.assert_not_called()

    def test_detalhamento_desativado(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_desempenho_por_modelo",
        ) as carregar:

            streamlit.checkbox.return_value = False

            self.renderizar_modelos()

            carregar.assert_not_called()

    def test_detalhamento_ativado(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_desempenho_por_modelo",
            return_value=[self.metricas],
        ) as carregar:

            streamlit.checkbox.return_value = True

            self.renderizar_modelos()

            carregar.assert_called_once_with(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.modelos,
                provedor="gemini",
                modelo="modelo-a",
                meta_ms=5000.0,
            )

            streamlit.dataframe.assert_called_once()

            streamlit.bar_chart.assert_called_once()

    def test_detalhamento_detecta_divergencia(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_desempenho_por_modelo",
            return_value=[],
        ):

            streamlit.checkbox.return_value = True

            self.renderizar_modelos()

            streamlit.warning.assert_called_once()

            streamlit.dataframe.assert_not_called()

    def test_detalhamento_trata_falha(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_desempenho_por_modelo",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ):

            streamlit.checkbox.return_value = True

            self.renderizar_modelos()

            streamlit.error.assert_called_once()

            self.assertNotIn(
                "Informacao interna sensivel",
                streamlit.error.call_args.args[0],
            )

    def test_painel_completo(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_modelos_desempenho",
            return_value=self.modelos,
        ), patch.object(
            pmd,
            "selecionar_filtros_desempenho",
            return_value=("gemini", "modelo-a"),
        ), patch.object(
            pmd,
            "selecionar_meta_desempenho",
            return_value=5000.0,
        ), patch.object(
            pmd,
            "carregar_metricas_desempenho",
            return_value=self.metricas,
        ) as carregar, patch.object(
            pmd,
            "renderizar_resumo_desempenho",
        ) as resumo, patch.object(
            pmd,
            "renderizar_percentis",
        ) as percentis, patch.object(
            pmd,
            "renderizar_cobertura_duracoes",
        ) as cobertura, patch.object(
            pmd,
            "renderizar_meta_desempenho",
        ) as meta, patch.object(
            pmd,
            "renderizar_comparacao_sucesso_erro",
        ) as comparacao, patch.object(
            pmd,
            "renderizar_desempenho_por_modelo",
        ) as modelos:

            pmd.renderizar_metricas_desempenho(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            carregar.assert_called_once_with(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                provedor="gemini",
                modelo="modelo-a",
                meta_ms=5000.0,
            )

            resumo.assert_called_once_with(
                self.metricas
            )

            percentis.assert_called_once()

            cobertura.assert_called_once()

            meta.assert_called_once()

            comparacao.assert_called_once()

            modelos.assert_called_once()

            streamlit.error.assert_not_called()

    def test_painel_trata_falha_modelos(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_modelos_desempenho",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ), patch.object(
            pmd,
            "carregar_metricas_desempenho",
        ) as carregar:

            pmd.renderizar_metricas_desempenho(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            carregar.assert_not_called()

            streamlit.error.assert_called_once()

            self.assertNotIn(
                "Informacao interna sensivel",
                streamlit.error.call_args.args[0],
            )

    def test_painel_trata_meta_invalida(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_modelos_desempenho",
            return_value=self.modelos,
        ), patch.object(
            pmd,
            "selecionar_filtros_desempenho",
            return_value=(None, None),
        ), patch.object(
            pmd,
            "selecionar_meta_desempenho",
            side_effect=md.ErroMetricasDesempenhoIA(
                "Meta invalida"
            ),
        ), patch.object(
            pmd,
            "carregar_metricas_desempenho",
        ) as carregar:

            pmd.renderizar_metricas_desempenho(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            carregar.assert_not_called()

            streamlit.error.assert_called_once()

    def test_painel_trata_falha_metricas(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit, patch.object(
            pmd,
            "carregar_modelos_desempenho",
            return_value=self.modelos,
        ), patch.object(
            pmd,
            "selecionar_filtros_desempenho",
            return_value=(None, None),
        ), patch.object(
            pmd,
            "selecionar_meta_desempenho",
            return_value=5000.0,
        ), patch.object(
            pmd,
            "carregar_metricas_desempenho",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ), patch.object(
            pmd,
            "renderizar_resumo_desempenho",
        ) as resumo:

            pmd.renderizar_metricas_desempenho(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            resumo.assert_not_called()

            streamlit.error.assert_called_once()

            self.assertNotIn(
                "Informacao interna sensivel",
                streamlit.error.call_args.args[0],
            )


class TestIntegracaoPainelDesempenho(unittest.TestCase):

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
        data=None,
    ):

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = pu.registrar_utilizacao_ia(
                sessao,
                empresa_id=(
                    self.empresa_id
                    if empresa_id is None
                    else empresa_id
                ),
                usuario_id=(
                    self.usuario_id
                    if usuario_id is None
                    else usuario_id
                ),
                chamada=(
                    self.chamada
                    if chamada is None
                    else chamada
                ),
            )

            registro.criado_em_utc = (
                self.referencia
                if data is None
                else data
            )

            sessao.flush()

    def carregar_metricas(self, **alteracoes):

        argumentos = {
            "empresa_id": self.empresa_id,
            "periodo": self.periodo,
        }

        argumentos.update(alteracoes)

        return pmd.carregar_metricas_desempenho(
            self.fabrica,
            **argumentos,
        )

    def carregar_modelos(self):

        return pmd.carregar_modelos_desempenho(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
        )

    def test_empresa_sem_chamadas(self):

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            0,
        )

        self.assertIsNone(
            metricas.p95_ms
        )

    def test_primeira_chamada_monitorada(self):

        self.registrar()

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            2597.827,
        )

        self.assertEqual(
            metricas.p95_segundos,
            2.598,
        )

        self.assertEqual(
            metricas.percentual_dentro_meta,
            100.0,
        )

    def test_consolida_multiplas_duracoes(self):

        for duracao in (
            1000,
            2000,
            3000,
            4000,
            5000,
        ):

            self.registrar(
                replace(
                    self.chamada,
                    duracao_ms=duracao,
                )
            )

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.duracao_media_ms,
            3000.0,
        )

        self.assertEqual(
            metricas.p50_ms,
            3000.0,
        )

        self.assertEqual(
            metricas.p95_ms,
            5000.0,
        )

    def test_meta_personalizada(self):

        self.registrar(
            replace(
                self.chamada,
                duracao_ms=1000,
            )
        )

        self.registrar(
            replace(
                self.chamada,
                duracao_ms=3000,
            )
        )

        metricas = self.carregar_metricas(
            meta_ms=2000,
        )

        self.assertEqual(
            metricas.percentual_dentro_meta,
            50.0,
        )

    def test_isolamento_entre_empresas(self):

        self.registrar()

        self.registrar(
            chamada=replace(
                self.chamada,
                duracao_ms=9000,
            ),
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            2597.827,
        )

    def test_respeita_filtro_periodo(self):

        self.registrar()

        periodo = pm.resolver_periodo(
            "ontem",
            referencia=self.referencia,
        )

        metricas = self.carregar_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            0,
        )

    def test_respeita_filtro_modelo(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
                duracao_ms=9000,
            )
        )

        metricas = self.carregar_metricas(
            modelo="gemini-3.5-flash-lite"
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

    def test_respeita_filtro_provedor(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                provedor="outro-provedor",
            )
        )

        metricas = self.carregar_metricas(
            provedor="gemini"
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

    def test_carrega_modelos(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
            )
        )

        modelos = self.carregar_modelos()

        self.assertEqual(
            len(modelos),
            2,
        )

    def test_carrega_desempenho_por_modelo(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
                duracao_ms=9000,
            )
        )

        resultados = (
            pmd.carregar_desempenho_por_modelo(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.carregar_modelos(),
            )
        )

        self.assertEqual(
            len(resultados),
            2,
        )

        self.assertTrue(
            pmd.verificar_consistencia_desempenho_modelos(
                self.carregar_metricas(),
                resultados,
            )
        )

    def test_detalhamento_filtrado_por_modelo(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
            )
        )

        resultados = (
            pmd.carregar_desempenho_por_modelo(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.carregar_modelos(),
                provedor="gemini",
                modelo="gemini-3.5-flash-lite",
            )
        )

        self.assertEqual(
            len(resultados),
            1,
        )

        self.assertEqual(
            resultados[0].modelo,
            "gemini-3.5-flash-lite",
        )

    def test_detalhamento_respeita_meta(self):

        self.registrar()

        resultados = (
            pmd.carregar_desempenho_por_modelo(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.carregar_modelos(),
                meta_ms=2000,
            )
        )

        self.assertEqual(
            resultados[0].meta_ms,
            2000.0,
        )

        self.assertEqual(
            resultados[0].chamadas_acima_meta,
            1,
        )

    def test_media_chamadas_com_erro(self):

        self.registrar()

        chamada_erro = replace(
            self.chamada,
            sucesso=False,
            duracao_ms=500.0,
            tipo_erro="ErroAPI",
            codigo_erro=429,
            consumo=mi.ConsumoTokens(),
        )

        self.registrar(chamada_erro)

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.chamadas_erro,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_erro_ms,
            500.0,
        )

        self.assertEqual(
            metricas.duracao_media_sucesso_ms,
            2597.827,
        )

    def test_rejeita_empresa_inexistente(self):

        with self.assertRaises(ValueError):

            self.carregar_metricas(
                empresa_id="empresa-inexistente"
            )

    def test_limites_do_periodo(self):

        periodo = pm.resolver_periodo(
            "hoje",
            referencia=self.referencia,
        )

        datas = (
            periodo.inicio_utc
            - timedelta(microseconds=1),

            periodo.inicio_utc,

            periodo.fim_utc
            - timedelta(microseconds=1),

            periodo.fim_utc,
        )

        for data in datas:

            self.registrar(data=data)

        metricas = self.carregar_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

    def test_renderiza_painel_com_dados_do_banco(self):

        self.registrar()

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            streamlit.number_input.return_value = 5.0

            streamlit.checkbox.return_value = True

            pmd.renderizar_metricas_desempenho(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            streamlit.error.assert_not_called()

            streamlit.warning.assert_not_called()

            self.assertTrue(
                streamlit.dataframe.called
            )

            self.assertTrue(
                streamlit.bar_chart.called
            )

    def test_renderiza_empresa_sem_chamadas(self):

        with patch.object(
            pmd,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            streamlit.number_input.return_value = 5.0

            pmd.renderizar_metricas_desempenho(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            streamlit.error.assert_not_called()

            streamlit.bar_chart.assert_not_called()

            streamlit.progress.assert_not_called()

            streamlit.checkbox.assert_not_called()


if __name__ == "__main__":
    unittest.main()