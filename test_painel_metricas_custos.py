import unittest

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import banco
import painel_metricas_custos as pmc
import metricas_custos_ia as mc
import conversao_monetaria_ia as cm
import periodos_metricas as pm
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu

from modelos import Empresa, Usuario


def criar_metricas_teste(**alteracoes):

    dados = {
        "empresa_id": "empresa-teste",
        "provedor": "gemini",
        "modelo": "modelo-a",
        "total_chamadas": 100,
        "chamadas_sucesso": 100,
        "chamadas_erro": 0,
        "chamadas_com_tarifa": 100,
        "chamadas_sem_tarifa": 0,
        "chamadas_custo_determinado": 100,
        "chamadas_custo_indeterminado": 0,
        "chamadas_dados_invalidos": 0,
        "custo_entrada_usd": Decimal("0.015"),
        "custo_saida_usd": Decimal("0.050"),
        "custo_pensamento_usd": Decimal("0.025"),
        "custo_cache_usd": Decimal("0.0015"),
        "custo_conhecido_usd": Decimal("0.0915"),
    }

    dados.update(alteracoes)

    return mc.MetricasCustosIA(**dados)


def criar_metricas_parciais():

    return criar_metricas_teste(
        total_chamadas=200,
        chamadas_sucesso=200,
        chamadas_com_tarifa=150,
        chamadas_sem_tarifa=50,
        chamadas_custo_determinado=100,
        chamadas_custo_indeterminado=100,
        motivos_indeterminacao=(
            ("tarifa_nao_encontrada", 50),
            ("custo_cache_indeterminado", 50),
        ),
    )


def criar_metricas_indeterminadas():

    return mc.MetricasCustosIA(
        empresa_id="empresa-teste",
        total_chamadas=10,
        chamadas_sucesso=10,
        chamadas_sem_tarifa=10,
        chamadas_custo_indeterminado=10,
        motivos_indeterminacao=(
            ("tarifa_nao_encontrada", 10),
        ),
    )


def criar_cotacao_teste():

    return cm.CotacaoCambial(
        valor=Decimal("5.50"),
        data_referencia=date(2026, 11, 27),
        fonte="Cotação fictícia de teste",
    )


def preparar_colunas(streamlit):

    streamlit.columns.side_effect = (
        lambda quantidade: tuple(
            MagicMock()
            for _ in range(quantidade)
        )
    )


class TestFormatacaoFinanceira(unittest.TestCase):

    def test_formata_inteiro_zero(self):

        self.assertEqual(
            pmc.formatar_inteiro(0),
            "0",
        )

    def test_formata_inteiro_milhar(self):

        self.assertEqual(
            pmc.formatar_inteiro(1500),
            "1.500",
        )

    def test_formata_inteiro_milhao(self):

        self.assertEqual(
            pmc.formatar_inteiro(1500000),
            "1.500.000",
        )

    def test_formata_percentual(self):

        self.assertEqual(
            pmc.formatar_percentual(95.25),
            "95,25%",
        )

    def test_formata_percentual_zero(self):

        self.assertEqual(
            pmc.formatar_percentual(0),
            "0,00%",
        )

    def test_formata_usd(self):

        self.assertEqual(
            pmc.formatar_usd(
                Decimal("0.0915")
            ),
            "US$ 0.091500",
        )

    def test_formata_usd_zero(self):

        self.assertEqual(
            pmc.formatar_usd(
                Decimal("0")
            ),
            "US$ 0.000000",
        )

    def test_formata_usd_indeterminado(self):

        self.assertEqual(
            pmc.formatar_usd(None),
            "Indeterminado",
        )

    def test_formata_usd_oito_casas(self):

        self.assertEqual(
            pmc.formatar_usd(
                Decimal("0.000915"),
                casas_decimais=8,
            ),
            "US$ 0.00091500",
        )

    def test_formata_brl(self):

        self.assertEqual(
            pmc.formatar_brl(
                Decimal("0.50325")
            ),
            "R$ 0,503250",
        )

    def test_formata_brl_zero(self):

        self.assertEqual(
            pmc.formatar_brl(
                Decimal("0")
            ),
            "R$ 0,000000",
        )

    def test_formata_brl_indeterminado(self):

        self.assertEqual(
            pmc.formatar_brl(None),
            "Indeterminado",
        )

    def test_formata_brl_oito_casas(self):

        self.assertEqual(
            pmc.formatar_brl(
                Decimal("0.0050325"),
                casas_decimais=8,
            ),
            "R$ 0,00503250",
        )


class TestFiltrosFinanceiros(unittest.TestCase):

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

    def test_filtros_sem_selecao(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            resultado = (
                pmc.selecionar_filtros_financeiros(
                    self.modelos,
                    empresa_id=self.empresa_id,
                )
            )

            self.assertEqual(
                resultado,
                (None, None),
            )

    def test_filtro_por_provedor(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                "gemini",
                None,
            )

            resultado = (
                pmc.selecionar_filtros_financeiros(
                    self.modelos,
                    empresa_id=self.empresa_id,
                )
            )

            self.assertEqual(
                resultado,
                ("gemini", None),
            )

            opcoes_modelos = (
                streamlit.selectbox
                .call_args_list[1]
                .kwargs["options"]
            )

            self.assertEqual(
                opcoes_modelos,
                [None, "modelo-a", "modelo-b"],
            )

    def test_filtro_por_modelo(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                "gemini",
                "modelo-b",
            )

            resultado = (
                pmc.selecionar_filtros_financeiros(
                    self.modelos,
                    empresa_id=self.empresa_id,
                )
            )

            self.assertEqual(
                resultado,
                ("gemini", "modelo-b"),
            )

    def test_filtros_sem_modelos_disponiveis(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            resultado = (
                pmc.selecionar_filtros_financeiros(
                    [],
                    empresa_id=self.empresa_id,
                )
            )

            self.assertEqual(
                resultado,
                (None, None),
            )

    def test_chaves_filtros_incluem_empresa(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            pmc.selecionar_filtros_financeiros(
                self.modelos,
                empresa_id=self.empresa_id,
            )

            for chamada in (
                streamlit.selectbox.call_args_list
            ):

                self.assertIn(
                    self.empresa_id,
                    chamada.kwargs["key"],
                )


class TestReferenciaTarifaria(unittest.TestCase):

    def test_tarifa_historica_padrao(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            streamlit.checkbox.return_value = False

            resultado = (
                pmc.selecionar_referencia_tarifaria(
                    "empresa-teste"
                )
            )

            self.assertIsNone(resultado)

            streamlit.date_input.assert_not_called()

    def test_simulacao_tarifaria(self):

        referencia = date(2026, 11, 27)

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            streamlit.checkbox.return_value = True

            streamlit.date_input.return_value = (
                referencia
            )

            resultado = (
                pmc.selecionar_referencia_tarifaria(
                    "empresa-teste"
                )
            )

            self.assertEqual(
                resultado,
                referencia,
            )

            streamlit.warning.assert_called_once()


class TestSelecaoCotacao(unittest.TestCase):

    def preparar_cotacao(
        self,
        streamlit,
        valor,
        fonte="Fonte de teste",
    ):

        preparar_colunas(streamlit)

        streamlit.checkbox.return_value = True

        streamlit.text_input.side_effect = (
            valor,
            fonte,
        )

        streamlit.date_input.return_value = (
            date(2026, 11, 27)
        )

    def test_conversao_desativada(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            streamlit.checkbox.return_value = False

            resultado = pmc.selecionar_cotacao(
                "empresa-teste"
            )

            self.assertIsNone(resultado)

            streamlit.text_input.assert_not_called()

    def test_cotacao_com_virgula(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            self.preparar_cotacao(
                streamlit,
                "5,50",
            )

            resultado = pmc.selecionar_cotacao(
                "empresa-teste"
            )

            self.assertEqual(
                resultado.valor,
                Decimal("5.50"),
            )

    def test_cotacao_com_ponto(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            self.preparar_cotacao(
                streamlit,
                "5.50",
            )

            resultado = pmc.selecionar_cotacao(
                "empresa-teste"
            )

            self.assertEqual(
                resultado.valor,
                Decimal("5.50"),
            )

    def test_cotacao_preserva_fonte_e_data(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            self.preparar_cotacao(
                streamlit,
                "5,50",
                "Fonte informada",
            )

            resultado = pmc.selecionar_cotacao(
                "empresa-teste"
            )

            self.assertEqual(
                resultado.fonte,
                "Fonte informada",
            )

            self.assertEqual(
                resultado.data_referencia,
                date(2026, 11, 27),
            )

    def test_cotacao_vazia(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            self.preparar_cotacao(
                streamlit,
                "",
            )

            resultado = pmc.selecionar_cotacao(
                "empresa-teste"
            )

            self.assertIsNone(resultado)

            streamlit.info.assert_called_once()

    def test_cotacoes_invalidas(self):

        for valor in (
            "0",
            "-5",
            "abc",
            "NaN",
            "Infinity",
        ):

            with self.subTest(valor=valor):

                with patch.object(
                    pmc,
                    "st",
                ) as streamlit:

                    self.preparar_cotacao(
                        streamlit,
                        valor,
                    )

                    resultado = (
                        pmc.selecionar_cotacao(
                            "empresa-teste"
                        )
                    )

                    self.assertIsNone(resultado)

                    streamlit.error.assert_called_once()

    def test_cotacao_com_fonte_invalida(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            self.preparar_cotacao(
                streamlit,
                "5,50",
                "",
            )

            resultado = pmc.selecionar_cotacao(
                "empresa-teste"
            )

            self.assertIsNone(resultado)

            streamlit.error.assert_called_once()


class TestComposicaoCustos(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

        self.cotacao = criar_cotacao_teste()

    def test_quatro_categorias(self):

        dados = pmc.gerar_composicao_custos(
            self.metricas
        )

        self.assertEqual(
            len(dados),
            4,
        )

    def test_categorias_esperadas(self):

        dados = pmc.gerar_composicao_custos(
            self.metricas
        )

        categorias = {
            item["Categoria"]
            for item in dados
        }

        self.assertEqual(
            categorias,
            {
                "Entrada",
                "Saída",
                "Pensamento",
                "Cache",
            },
        )

    def test_composicao_preserva_precisao(self):

        dados = pmc.gerar_composicao_custos(
            self.metricas
        )

        total = sum(
            Decimal(item["Custo USD"])
            for item in dados
        )

        self.assertEqual(
            total,
            self.metricas.custo_conhecido_usd,
        )

    def test_composicao_sem_conversao(self):

        dados = pmc.gerar_composicao_custos(
            self.metricas
        )

        self.assertTrue(
            all(
                "Custo BRL" not in item
                for item in dados
            )
        )

    def test_composicao_com_conversao(self):

        dados = pmc.gerar_composicao_custos(
            self.metricas,
            self.cotacao,
        )

        self.assertTrue(
            all(
                "Custo BRL" in item
                for item in dados
            )
        )

        total = sum(
            Decimal(item["Custo BRL"])
            for item in dados
        )

        self.assertEqual(
            total,
            Decimal("0.50325"),
        )

    def test_composicao_preserva_valores_pequenos(self):

        metricas = replace(
            self.metricas,
            custo_entrada_usd=Decimal(
                "0.000000000123456789"
            ),
        )

        dados = pmc.gerar_composicao_custos(
            metricas
        )

        self.assertEqual(
            dados[0]["Custo USD"],
            "0.000000000123456789",
        )

    def test_composicao_nao_modifica_metricas(self):

        original = replace(self.metricas)

        pmc.gerar_composicao_custos(
            self.metricas,
            self.cotacao,
        )

        self.assertEqual(
            self.metricas,
            original,
        )


class TestMotivosIndeterminacao(unittest.TestCase):

    def test_sem_motivos(self):

        metricas = criar_metricas_teste()

        self.assertEqual(
            pmc.gerar_tabela_motivos(metricas),
            [],
        )

    def test_traduz_motivos(self):

        metricas = criar_metricas_indeterminadas()

        dados = pmc.gerar_tabela_motivos(
            metricas
        )

        self.assertEqual(
            dados[0]["Motivo"],
            "Tarifa não encontrada",
        )

        self.assertEqual(
            dados[0]["Ocorrências"],
            10,
        )

    def test_ordena_por_quantidade(self):

        metricas = criar_metricas_teste(
            motivos_indeterminacao=(
                ("custo_cache_indeterminado", 5),
                ("tarifa_nao_encontrada", 20),
                ("dados_consumo_invalidos", 10),
            )
        )

        dados = pmc.gerar_tabela_motivos(
            metricas
        )

        self.assertEqual(
            [
                item["Ocorrências"]
                for item in dados
            ],
            [20, 10, 5],
        )

    def test_preserva_motivo_desconhecido(self):

        metricas = criar_metricas_teste(
            motivos_indeterminacao=(
                ("novo_motivo", 3),
            )
        )

        dados = pmc.gerar_tabela_motivos(
            metricas
        )

        self.assertEqual(
            dados[0]["Motivo"],
            "novo_motivo",
        )

    def test_multiplos_motivos_na_mesma_chamada(self):

        metricas = criar_metricas_teste(
            chamadas_custo_indeterminado=10,
            motivos_indeterminacao=(
                ("custo_cache_indeterminado", 10),
                ("custo_entrada_indeterminado", 10),
            ),
        )

        dados = pmc.gerar_tabela_motivos(
            metricas
        )

        total = sum(
            item["Ocorrências"]
            for item in dados
        )

        self.assertEqual(total, 20)


class TestTabelaCustosModelos(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

        self.cotacao = criar_cotacao_teste()

    def test_tabela_modelo(self):

        dados = pmc.gerar_tabela_custos_modelos(
            [self.metricas]
        )

        self.assertEqual(
            dados[0]["Modelo"],
            "modelo-a",
        )

        self.assertEqual(
            dados[0]["Chamadas"],
            100,
        )

        self.assertEqual(
            Decimal(dados[0]["Custo total USD"]),
            Decimal("0.0915"),
        )

    def test_tabela_preserva_custo_indeterminado(self):

        metricas = criar_metricas_parciais()

        dados = pmc.gerar_tabela_custos_modelos(
            [metricas]
        )

        self.assertIsNone(
            dados[0]["Custo total USD"]
        )

        self.assertEqual(
            dados[0]["Situação"],
            "Parcial",
        )

    def test_tabela_converte_brl(self):

        dados = pmc.gerar_tabela_custos_modelos(
            [self.metricas],
            self.cotacao,
        )

        self.assertEqual(
            Decimal(dados[0]["Custo total BRL"]),
            Decimal("0.50325"),
        )

    def test_tabela_conversao_indeterminada(self):

        metricas = criar_metricas_parciais()

        dados = pmc.gerar_tabela_custos_modelos(
            [metricas],
            self.cotacao,
        )

        self.assertIsNone(
            dados[0]["Custo total BRL"]
        )

        self.assertEqual(
            Decimal(
                dados[0]["Custo conhecido BRL"]
            ),
            Decimal("0.50325"),
        )

    def test_tabela_preserva_cobertura_financeira(self):

        metricas = criar_metricas_parciais()

        dados = pmc.gerar_tabela_custos_modelos(
            [metricas]
        )

        self.assertEqual(
            dados[0]["Cobertura financeira (%)"],
            50.0,
        )

    def test_tabela_ordena_por_custo_conhecido(self):

        modelos = [
            criar_metricas_teste(
                modelo="modelo-a",
                custo_conhecido_usd=Decimal("1"),
            ),
            criar_metricas_teste(
                modelo="modelo-b",
                custo_conhecido_usd=Decimal("10"),
            ),
            criar_metricas_teste(
                modelo="modelo-c",
                custo_conhecido_usd=Decimal("5"),
            ),
        ]

        dados = pmc.gerar_tabela_custos_modelos(
            modelos
        )

        self.assertEqual(
            [
                item["Modelo"]
                for item in dados
            ],
            ["modelo-b", "modelo-c", "modelo-a"],
        )

    def test_desempate_por_provedor(self):

        modelos = [
            criar_metricas_teste(
                provedor="provedor-b",
            ),
            criar_metricas_teste(
                provedor="provedor-a",
            ),
        ]

        dados = pmc.gerar_tabela_custos_modelos(
            modelos
        )

        self.assertEqual(
            dados[0]["Provedor"],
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

        dados = pmc.gerar_tabela_custos_modelos(
            modelos
        )

        self.assertEqual(
            dados[0]["Modelo"],
            "modelo-a",
        )

    def test_tabela_vazia(self):

        self.assertEqual(
            pmc.gerar_tabela_custos_modelos([]),
            [],
        )

    def test_tabela_nao_exibe_ids_internos(self):

        dados = pmc.gerar_tabela_custos_modelos(
            [self.metricas]
        )

        self.assertNotIn(
            "empresa_id",
            dados[0],
        )

        self.assertNotIn(
            "usuario_id",
            dados[0],
        )


class TestConsistenciaFinanceira(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

    def test_modelo_consistente(self):

        self.assertTrue(
            pmc.verificar_consistencia_custos_modelos(
                self.metricas,
                [self.metricas],
            )
        )

    def test_multiplos_modelos_consistentes(self):

        primeiro = criar_metricas_teste(
            modelo="modelo-a"
        )

        segundo = criar_metricas_teste(
            modelo="modelo-b"
        )

        consolidado = criar_metricas_teste(
            provedor=None,
            modelo=None,
            total_chamadas=200,
            chamadas_sucesso=200,
            chamadas_com_tarifa=200,
            chamadas_custo_determinado=200,
            custo_entrada_usd=Decimal("0.030"),
            custo_saida_usd=Decimal("0.100"),
            custo_pensamento_usd=Decimal("0.050"),
            custo_cache_usd=Decimal("0.003"),
            custo_conhecido_usd=Decimal("0.183"),
        )

        self.assertTrue(
            pmc.verificar_consistencia_custos_modelos(
                consolidado,
                [primeiro, segundo],
            )
        )

    def test_detecta_divergencia_contadores(self):

        campos = (
            "total_chamadas",
            "chamadas_sucesso",
            "chamadas_erro",
            "chamadas_com_tarifa",
            "chamadas_sem_tarifa",
            "chamadas_custo_determinado",
            "chamadas_custo_indeterminado",
            "chamadas_dados_invalidos",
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
                    pmc.verificar_consistencia_custos_modelos(
                        self.metricas,
                        [alterado],
                    )
                )

    def test_detecta_divergencia_monetaria(self):

        campos = (
            "custo_entrada_usd",
            "custo_saida_usd",
            "custo_pensamento_usd",
            "custo_cache_usd",
            "custo_conhecido_usd",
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
                            )
                            + Decimal("0.00000001")
                        )
                    },
                )

                self.assertFalse(
                    pmc.verificar_consistencia_custos_modelos(
                        self.metricas,
                        [alterado],
                    )
                )

    def test_consistencia_sem_chamadas(self):

        metricas = mc.MetricasCustosIA(
            empresa_id="empresa-teste"
        )

        self.assertTrue(
            pmc.verificar_consistencia_custos_modelos(
                metricas,
                [],
            )
        )

    def test_modelos_ausentes_com_chamadas(self):

        self.assertFalse(
            pmc.verificar_consistencia_custos_modelos(
                self.metricas,
                [],
            )
        )


class TestRenderizacaoFinanceira(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_teste()

        self.cotacao = criar_cotacao_teste()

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

    def test_resumo_financeiro_usd(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_resumo_financeiro(
                self.metricas
            )

            self.assertEqual(
                streamlit.columns.call_count,
                1,
            )

            streamlit.warning.assert_not_called()

    def test_resumo_financeiro_usd_e_brl(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_resumo_financeiro(
                self.metricas,
                self.cotacao,
            )

            self.assertEqual(
                streamlit.columns.call_count,
                2,
            )

    def test_resumo_sem_chamadas(self):

        metricas = mc.MetricasCustosIA(
            empresa_id=self.empresa_id
        )

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_resumo_financeiro(
                metricas
            )

            streamlit.info.assert_called_once()

    def test_resumo_parcial_exibe_aviso(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_resumo_financeiro(
                criar_metricas_parciais()
            )

            streamlit.warning.assert_called_once()

    def test_resumo_indeterminado_nao_indica_gratuidade(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_resumo_financeiro(
                criar_metricas_indeterminadas()
            )

            mensagem = (
                streamlit.warning.call_args.args[0]
            )

            self.assertIn(
                "não significa utilização gratuita",
                mensagem,
            )

    def test_cobertura_financeira(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_cobertura_financeira(
                self.metricas
            )

            self.assertEqual(
                streamlit.progress.call_count,
                2,
            )

            valores = [
                chamada.args[0]
                for chamada in
                streamlit.progress.call_args_list
            ]

            self.assertEqual(
                valores,
                [1.0, 1.0],
            )

    def test_cobertura_financeira_parcial(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_cobertura_financeira(
                criar_metricas_parciais()
            )

            valores = [
                chamada.args[0]
                for chamada in
                streamlit.progress.call_args_list
            ]

            self.assertEqual(
                valores,
                [0.5, 0.75],
            )

    def test_cobertura_sem_chamadas(self):

        metricas = mc.MetricasCustosIA(
            empresa_id=self.empresa_id
        )

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_cobertura_financeira(
                metricas
            )

            streamlit.progress.assert_not_called()

    def test_cobertura_dados_invalidos(self):

        metricas = criar_metricas_teste(
            chamadas_dados_invalidos=1
        )

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            pmc.renderizar_cobertura_financeira(
                metricas
            )

            mensagens = [
                chamada.args[0]
                for chamada in
                streamlit.caption.call_args_list
            ]

            self.assertTrue(
                any(
                    "dados inválidos" in mensagem
                    for mensagem in mensagens
                )
            )

    def test_grafico_composicao(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            pmc.renderizar_composicao_custos(
                self.metricas,
                self.cotacao,
            )

            streamlit.bar_chart.assert_called_once()

            streamlit.dataframe.assert_called_once()

    def test_composicao_sem_custo_determinado(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            pmc.renderizar_composicao_custos(
                criar_metricas_indeterminadas()
            )

            streamlit.bar_chart.assert_not_called()

            streamlit.dataframe.assert_not_called()

            streamlit.info.assert_called_once()

    def test_composicao_com_custo_zero_conhecido(self):

        metricas = criar_metricas_teste(
            custo_entrada_usd=Decimal("0"),
            custo_saida_usd=Decimal("0"),
            custo_pensamento_usd=Decimal("0"),
            custo_cache_usd=Decimal("0"),
            custo_conhecido_usd=Decimal("0"),
        )

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            pmc.renderizar_composicao_custos(
                metricas
            )

            streamlit.bar_chart.assert_not_called()

            streamlit.dataframe.assert_called_once()

            streamlit.info.assert_called_once()

    def test_renderiza_motivos(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            pmc.renderizar_motivos_indeterminacao(
                criar_metricas_parciais()
            )

            streamlit.dataframe.assert_called_once()

    def test_renderiza_sem_motivos(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            pmc.renderizar_motivos_indeterminacao(
                self.metricas
            )

            streamlit.info.assert_called_once()

            streamlit.dataframe.assert_not_called()

    def test_detalhamento_desativado_nao_consulta_banco(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_custos_por_modelo",
        ) as carregar:

            streamlit.checkbox.return_value = False

            pmc.renderizar_custos_por_modelo(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.modelos,
                metricas=self.metricas,
                cotacao=None,
            )

            carregar.assert_not_called()

    def test_detalhamento_ativado(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_custos_por_modelo",
            return_value=[self.metricas],
        ) as carregar:

            streamlit.checkbox.return_value = True

            pmc.renderizar_custos_por_modelo(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.modelos,
                metricas=self.metricas,
                cotacao=self.cotacao,
            )

            carregar.assert_called_once()

            streamlit.dataframe.assert_called_once()

            streamlit.bar_chart.assert_called_once()

    def test_detalhamento_detecta_divergencia(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_custos_por_modelo",
            return_value=[],
        ):

            streamlit.checkbox.return_value = True

            pmc.renderizar_custos_por_modelo(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.modelos,
                metricas=self.metricas,
                cotacao=None,
            )

            streamlit.warning.assert_called_once()

            streamlit.dataframe.assert_not_called()

    def test_detalhamento_trata_falha(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_custos_por_modelo",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ):

            streamlit.checkbox.return_value = True

            pmc.renderizar_custos_por_modelo(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                modelos=self.modelos,
                metricas=self.metricas,
                cotacao=None,
            )

            streamlit.error.assert_called_once()

            self.assertNotIn(
                "Informacao interna sensivel",
                streamlit.error.call_args.args[0],
            )

    def test_renderiza_catalogo_tarifas(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            pmc.renderizar_catalogo_tarifas()

            streamlit.dataframe.assert_called_once()

            dados = (
                streamlit.dataframe.call_args.args[0]
            )

            self.assertTrue(
                len(dados) > 0
            )

            self.assertIn(
                "Data de verificação",
                dados[0],
            )

            self.assertIn(
                "Fonte",
                dados[0],
            )

    def test_catalogo_vazio(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc.ti,
            "listar_tarifas",
            return_value=(),
        ):

            pmc.renderizar_catalogo_tarifas()

            streamlit.info.assert_called_once()

            streamlit.dataframe.assert_not_called()

    def test_painel_completo(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_modelos_financeiros",
            return_value=self.modelos,
        ), patch.object(
            pmc,
            "selecionar_filtros_financeiros",
            return_value=("gemini", "modelo-a"),
        ), patch.object(
            pmc,
            "selecionar_referencia_tarifaria",
            return_value=None,
        ), patch.object(
            pmc,
            "selecionar_cotacao",
            return_value=self.cotacao,
        ), patch.object(
            pmc,
            "carregar_metricas_financeiras",
            return_value=self.metricas,
        ) as carregar, patch.object(
            pmc,
            "renderizar_resumo_financeiro",
        ) as resumo, patch.object(
            pmc,
            "renderizar_cobertura_financeira",
        ) as cobertura, patch.object(
            pmc,
            "renderizar_composicao_custos",
        ) as composicao, patch.object(
            pmc,
            "renderizar_motivos_indeterminacao",
        ) as motivos, patch.object(
            pmc,
            "renderizar_custos_por_modelo",
        ) as modelos, patch.object(
            pmc,
            "renderizar_catalogo_tarifas",
        ) as catalogo:

            pmc.renderizar_metricas_custos(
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
                data_referencia_tarifas=None,
            )

            resumo.assert_called_once_with(
                self.metricas,
                self.cotacao,
            )

            cobertura.assert_called_once()

            composicao.assert_called_once()

            motivos.assert_called_once()

            modelos.assert_called_once()

            catalogo.assert_called_once()

            streamlit.error.assert_not_called()

    def test_painel_trata_falha_carregamento_modelos(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_modelos_financeiros",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ), patch.object(
            pmc,
            "carregar_metricas_financeiras",
        ) as carregar:

            pmc.renderizar_metricas_custos(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            streamlit.error.assert_called_once()

            carregar.assert_not_called()

            self.assertNotIn(
                "Informacao interna sensivel",
                streamlit.error.call_args.args[0],
            )

    def test_painel_trata_falha_calculo_financeiro(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_modelos_financeiros",
            return_value=self.modelos,
        ), patch.object(
            pmc,
            "selecionar_filtros_financeiros",
            return_value=(None, None),
        ), patch.object(
            pmc,
            "selecionar_referencia_tarifaria",
            return_value=None,
        ), patch.object(
            pmc,
            "selecionar_cotacao",
            return_value=None,
        ), patch.object(
            pmc,
            "carregar_metricas_financeiras",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ), patch.object(
            pmc,
            "renderizar_resumo_financeiro",
        ) as resumo:

            pmc.renderizar_metricas_custos(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            streamlit.error.assert_called_once()

            resumo.assert_not_called()

            self.assertNotIn(
                "Informacao interna sensivel",
                streamlit.error.call_args.args[0],
            )


class TestIntegracaoPainelFinanceiro(unittest.TestCase):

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
                tokens_pensamento=0,
                tokens_cache=0,
            ),
        )

        self.custo_unitario = Decimal(
            "0.0005062"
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

        return pmc.carregar_metricas_financeiras(
            self.fabrica,
            **argumentos,
        )

    def carregar_modelos(self):

        return pmc.carregar_modelos_financeiros(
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

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0"),
        )

    def test_carrega_custo_do_banco(self):

        self.registrar()

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

    def test_consolida_multiplas_chamadas(self):

        for _ in range(10):

            self.registrar()

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            10,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0.005062"),
        )

    def test_converte_custo_consolidado_brl(self):

        self.registrar()

        metricas = self.carregar_metricas()

        convertidas = cm.converter_metricas_custos(
            metricas=metricas,
            cotacao=criar_cotacao_teste(),
        )

        self.assertEqual(
            convertidas.custo_total_brl,
            Decimal("0.00278410"),
        )

    def test_preserva_metadados_incompletos(self):

        chamada = replace(
            self.chamada,
            consumo=replace(
                self.chamada.consumo,
                tokens_cache=None,
                tokens_pensamento=None,
            ),
        )

        self.registrar(chamada)

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.chamadas_custo_indeterminado,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_preserva_custo_parcial(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            consumo=replace(
                self.chamada.consumo,
                tokens_cache=None,
            ),
        )

        self.registrar(chamada)

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.cobertura_financeira,
            50.0,
        )

        self.assertEqual(
            metricas.custo_conhecido_usd,
            self.custo_unitario,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_modelo_sem_tarifa(self):

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-sem-tarifa",
            )
        )

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_respeita_vigencia_historica(self):

        self.registrar(
            data=datetime(
                2026, 11, 26, 23, 49,
                tzinfo=timezone.utc,
            )
        )

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_simulacao_tarifaria_explicita(self):

        self.registrar(
            data=datetime(
                2026, 11, 26, 23, 49,
                tzinfo=timezone.utc,
            )
        )

        metricas = self.carregar_metricas(
            data_referencia_tarifas=date(
                2026, 11, 27
            )
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

        self.assertEqual(
            metricas.data_referencia_tarifas,
            date(2026, 11, 27),
        )

    def test_isolamento_entre_empresas(self):

        self.registrar()

        self.registrar(
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        metricas = self.carregar_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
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
                modelo="outro-modelo",
            )
        )

        metricas = self.carregar_metricas(
            modelo="gemini-3.5-flash-lite"
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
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

    def test_carrega_modelos_financeiros(self):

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

    def test_carrega_custos_por_modelo(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
            )
        )

        modelos = self.carregar_modelos()

        custos = pmc.carregar_custos_por_modelo(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
            modelos=modelos,
        )

        self.assertEqual(
            len(custos),
            2,
        )

        self.assertTrue(
            pmc.verificar_consistencia_custos_modelos(
                self.carregar_metricas(),
                custos,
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

        custos = pmc.carregar_custos_por_modelo(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
            modelos=self.carregar_modelos(),
            provedor="gemini",
            modelo="gemini-3.5-flash-lite",
        )

        self.assertEqual(
            len(custos),
            1,
        )

        self.assertEqual(
            custos[0].custo_total_usd,
            self.custo_unitario,
        )

    def test_detalhamento_preserva_simulacao(self):

        self.registrar(
            data=datetime(
                2026, 11, 26, 23, 49,
                tzinfo=timezone.utc,
            )
        )

        custos = pmc.carregar_custos_por_modelo(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
            modelos=self.carregar_modelos(),
            data_referencia_tarifas=date(
                2026, 11, 27
            ),
        )

        self.assertEqual(
            custos[0].custo_total_usd,
            self.custo_unitario,
        )

    def test_rejeita_empresa_inexistente(self):

        with self.assertRaises(ValueError):

            self.carregar_metricas(
                empresa_id="empresa-inexistente"
            )

    def test_renderiza_painel_com_dados_do_banco(self):

        self.registrar()

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            streamlit.checkbox.side_effect = (
                False,
                False,
                True,
            )

            pmc.renderizar_metricas_custos(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            streamlit.error.assert_not_called()

            streamlit.warning.assert_not_called()

            self.assertTrue(
                streamlit.dataframe.called
            )

    def test_renderiza_empresa_sem_chamadas(self):

        with patch.object(
            pmc,
            "st",
        ) as streamlit:

            preparar_colunas(streamlit)

            streamlit.selectbox.side_effect = (
                None,
                None,
            )

            streamlit.checkbox.side_effect = (
                False,
                False,
            )

            pmc.renderizar_metricas_custos(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            streamlit.error.assert_not_called()

            streamlit.bar_chart.assert_not_called()


if __name__ == "__main__":
    unittest.main()