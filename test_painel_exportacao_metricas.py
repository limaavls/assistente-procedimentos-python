import codecs
import csv
import io
import unittest

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import banco
import painel_exportacao_metricas as pe
import exportacao_metricas_ia as ex
import periodos_metricas as pm
import metricas_custos_ia as mc
import metricas_desempenho_ia as md
import conversao_monetaria_ia as cm
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu

from modelos import Empresa, Usuario


REFERENCIA = datetime(
    2026, 11, 27, 15, 30,
    tzinfo=timezone.utc,
)


def ler_relatorio(arquivo):

    return list(
        csv.DictReader(
            io.StringIO(
                arquivo.conteudo.decode("utf-8-sig"),
                newline="",
            ),
            delimiter=";",
        )
    )


def criar_cotacao():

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


def criar_metricas_financeiras(**alteracoes):

    dados = {
        "empresa_id": "empresa-teste",
        "provedor": "gemini",
        "modelo": "modelo-a",
        "total_chamadas": 100,
        "chamadas_sucesso": 100,
        "chamadas_com_tarifa": 100,
        "chamadas_custo_determinado": 100,
        "custo_entrada_usd": Decimal("0.015"),
        "custo_saida_usd": Decimal("0.050"),
        "custo_pensamento_usd": Decimal("0.025"),
        "custo_cache_usd": Decimal("0.0015"),
        "custo_conhecido_usd": Decimal("0.0915"),
    }

    dados.update(alteracoes)

    return mc.MetricasCustosIA(**dados)


class TestTiposRelatorios(unittest.TestCase):

    def test_possui_cinco_relatorios(self):

        self.assertEqual(
            len(pe.TIPOS_RELATORIOS),
            5,
        )

    def test_tipos_esperados(self):

        self.assertEqual(
            set(pe.TIPOS_RELATORIOS),
            {
                "geral",
                "usuarios",
                "tokens",
                "financeiro",
                "desempenho",
            },
        )

    def test_valida_tipos_existentes(self):

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                self.assertEqual(
                    pe.validar_tipo_relatorio(tipo),
                    tipo,
                )

    def test_rejeita_tipos_invalidos(self):

        for tipo in (
            None,
            "",
            "inexistente",
            123,
            True,
            [],
        ):

            with self.subTest(tipo=tipo):

                with self.assertRaises(
                    pe.ErroPainelExportacaoMetricas
                ):

                    pe.validar_tipo_relatorio(tipo)

    def test_colunas_incluem_contexto(self):

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                colunas = pe.obter_colunas_relatorio(
                    tipo
                )

                self.assertEqual(
                    colunas[:len(pe.COLUNAS_CONTEXTO)],
                    pe.COLUNAS_CONTEXTO,
                )

    def test_colunas_sem_duplicacao(self):

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                colunas = pe.obter_colunas_relatorio(
                    tipo
                )

                self.assertEqual(
                    len(colunas),
                    len(set(colunas)),
                )

    def test_colunas_respeitam_limite_exportacao(self):

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                self.assertLessEqual(
                    len(
                        pe.obter_colunas_relatorio(tipo)
                    ),
                    ex.LIMITE_COLUNAS_EXPORTACAO,
                )

    def test_colunas_validas_no_motor_csv(self):

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                colunas = pe.obter_colunas_relatorio(
                    tipo
                )

                self.assertEqual(
                    ex.validar_colunas_csv(colunas),
                    colunas,
                )

    def test_rejeita_colunas_tipo_invalido(self):

        with self.assertRaises(
            pe.ErroPainelExportacaoMetricas
        ):

            pe.obter_colunas_relatorio(
                "desconhecido"
            )


class TestContextoRelatorios(unittest.TestCase):

    def setUp(self):

        self.empresa = SimpleNamespace(
            id="empresa-teste",
            nome="Empresa Teste",
            slug="empresa-teste",
        )

        self.periodo = pm.resolver_periodo(
            "personalizado",
            data_inicio=date(2026, 11, 1),
            data_fim=date(2026, 11, 27),
        )

    def test_identificador_periodo_personalizado(self):

        self.assertEqual(
            pe.obter_identificador_periodo(
                self.periodo
            ),
            "personalizado_2026-11-01_2026-11-27",
        )

    def test_identificador_todo_historico(self):

        periodo = pm.resolver_periodo(
            "todo_historico"
        )

        self.assertEqual(
            pe.obter_identificador_periodo(periodo),
            "todo_historico",
        )

    def test_contexto_preserva_empresa(self):

        contexto = pe.obter_contexto_relatorio(
            empresa=self.empresa,
            periodo=self.periodo,
            gerado_em=REFERENCIA,
        )

        self.assertEqual(
            contexto["Empresa"],
            "Empresa Teste",
        )

        self.assertEqual(
            contexto["Identificador da empresa"],
            "empresa-teste",
        )

    def test_contexto_preserva_datas(self):

        contexto = pe.obter_contexto_relatorio(
            empresa=self.empresa,
            periodo=self.periodo,
            gerado_em=REFERENCIA,
        )

        self.assertEqual(
            contexto["Data inicial"],
            date(2026, 11, 1),
        )

        self.assertEqual(
            contexto["Data final"],
            date(2026, 11, 27),
        )

    def test_contexto_preserva_data_geracao(self):

        contexto = pe.obter_contexto_relatorio(
            empresa=self.empresa,
            periodo=self.periodo,
            gerado_em=REFERENCIA,
        )

        self.assertEqual(
            contexto["Gerado em UTC"],
            REFERENCIA,
        )

    def test_adiciona_contexto_em_todas_as_linhas(self):

        registros = [
            {"Consultas": 10},
            {"Consultas": 20},
        ]

        contexto = {
            "Empresa": "Empresa Teste"
        }

        resultado = pe.adicionar_contexto_registros(
            registros,
            contexto,
        )

        self.assertEqual(
            resultado,
            [
                {
                    "Empresa": "Empresa Teste",
                    "Consultas": 10,
                },
                {
                    "Empresa": "Empresa Teste",
                    "Consultas": 20,
                },
            ],
        )

    def test_contexto_nao_modifica_registros(self):

        registros = [{"Consultas": 10}]

        pe.adicionar_contexto_registros(
            registros,
            {"Empresa": "Teste"},
        )

        self.assertEqual(
            registros,
            [{"Consultas": 10}],
        )

    def test_rejeita_sobrescrita_contexto(self):

        with self.assertRaises(
            pe.ErroPainelExportacaoMetricas
        ):

            pe.adicionar_contexto_registros(
                [{"Empresa": "Outra empresa"}],
                {"Empresa": "Empresa Teste"},
            )

    def test_contexto_sem_registros(self):

        self.assertEqual(
            pe.adicionar_contexto_registros(
                [],
                {"Empresa": "Teste"},
            ),
            [],
        )

    def test_percentual_disponivel(self):

        self.assertEqual(
            pe.percentual_disponivel(95.5, 100),
            95.5,
        )

    def test_percentual_zero_conhecido(self):

        self.assertEqual(
            pe.percentual_disponivel(0, 100),
            0,
        )

    def test_percentual_sem_denominador(self):

        self.assertIsNone(
            pe.percentual_disponivel(0, 0)
        )


class TestTransacaoLeitura(unittest.TestCase):

    def test_configura_postgresql_somente_leitura(self):

        sessao = MagicMock()

        sessao.get_bind.return_value.dialect.name = (
            "postgresql"
        )

        pe.preparar_transacao_leitura(sessao)

        sessao.execute.assert_called_once()

        comando = str(
            sessao.execute.call_args.args[0]
        )

        self.assertIn(
            "REPEATABLE READ",
            comando,
        )

        self.assertIn(
            "READ ONLY",
            comando,
        )

    def test_sqlite_nao_executa_comando_postgresql(self):

        sessao = MagicMock()

        sessao.get_bind.return_value.dialect.name = (
            "sqlite"
        )

        pe.preparar_transacao_leitura(sessao)

        sessao.execute.assert_not_called()


class TestLinhasFinanceiras(unittest.TestCase):

    def setUp(self):

        self.metricas = criar_metricas_financeiras()

    def test_preserva_decimal(self):

        linha = pe.gerar_linha_financeira(
            self.metricas,
            escopo="Consolidado",
        )

        self.assertIsInstance(
            linha["Custo conhecido USD"],
            Decimal,
        )

        self.assertEqual(
            linha["Custo conhecido USD"],
            Decimal("0.0915"),
        )

    def test_converte_para_reais(self):

        linha = pe.gerar_linha_financeira(
            self.metricas,
            escopo="Consolidado",
            cotacao=criar_cotacao(),
        )

        self.assertEqual(
            linha["Custo total BRL"],
            Decimal("0.50325"),
        )

    def test_preserva_cotacao(self):

        linha = pe.gerar_linha_financeira(
            self.metricas,
            escopo="Modelo",
            cotacao=criar_cotacao(),
        )

        self.assertEqual(
            linha["Cotação USD BRL"],
            Decimal("5.50"),
        )

        self.assertEqual(
            linha["Data da cotação"],
            date(2026, 11, 27),
        )

        self.assertEqual(
            linha["Fonte da cotação"],
            "Cotação fictícia de teste",
        )

    def test_sem_conversao_para_reais(self):

        linha = pe.gerar_linha_financeira(
            self.metricas,
            escopo="Consolidado",
        )

        for campo in (
            "Custo conhecido BRL",
            "Custo total BRL",
            "Custo médio BRL",
            "Cotação USD BRL",
            "Data da cotação",
            "Fonte da cotação",
        ):

            with self.subTest(campo=campo):

                self.assertIsNone(linha[campo])

    def test_preserva_custo_indeterminado(self):

        metricas = replace(
            self.metricas,
            total_chamadas=200,
            chamadas_sucesso=200,
            chamadas_com_tarifa=200,
            chamadas_custo_indeterminado=100,
        )

        linha = pe.gerar_linha_financeira(
            metricas,
            escopo="Consolidado",
            cotacao=criar_cotacao(),
        )

        self.assertIsNone(
            linha["Custo total USD"]
        )

        self.assertIsNone(
            linha["Custo total BRL"]
        )

        self.assertEqual(
            linha["Custo conhecido USD"],
            Decimal("0.0915"),
        )

        self.assertEqual(
            linha["Cobertura financeira (%)"],
            50.0,
        )

    def test_identifica_simulacao_tarifaria(self):

        metricas = replace(
            self.metricas,
            data_referencia_tarifas=date(
                2026, 11, 27
            ),
        )

        linha = pe.gerar_linha_financeira(
            metricas,
            escopo="Modelo",
        )

        self.assertTrue(
            linha["Simulação tarifária"]
        )

        self.assertEqual(
            linha["Data de referência tarifária"],
            date(2026, 11, 27),
        )

    def test_tarifa_historica_nao_e_simulacao(self):

        linha = pe.gerar_linha_financeira(
            self.metricas,
            escopo="Modelo",
        )

        self.assertFalse(
            linha["Simulação tarifária"]
        )

    def test_preserva_motivos_indeterminacao(self):

        metricas = replace(
            self.metricas,
            motivos_indeterminacao=(
                ("tarifa_nao_encontrada", 10),
                ("custo_cache_indeterminado", 5),
            ),
        )

        linha = pe.gerar_linha_financeira(
            metricas,
            escopo="Consolidado",
        )

        self.assertIn(
            "tarifa_nao_encontrada: 10",
            linha["Motivos de indeterminação"],
        )

        self.assertIn(
            "custo_cache_indeterminado: 5",
            linha["Motivos de indeterminação"],
        )

    def test_identifica_natureza_estimativa(self):

        linha = pe.gerar_linha_financeira(
            self.metricas,
            escopo="Consolidado",
        )

        self.assertIn(
            "Não representa faturamento efetivo",
            linha["Natureza dos valores"],
        )

    def test_sem_chamadas_preserva_percentuais_ausentes(self):

        metricas = mc.MetricasCustosIA(
            empresa_id="empresa-teste"
        )

        linha = pe.gerar_linha_financeira(
            metricas,
            escopo="Consolidado",
        )

        self.assertIsNone(
            linha["Cobertura financeira (%)"]
        )

        self.assertIsNone(
            linha["Cobertura tarifária (%)"]
        )

    def test_linha_corresponde_as_colunas(self):

        linha = pe.gerar_linha_financeira(
            self.metricas,
            escopo="Consolidado",
        )

        self.assertEqual(
            set(linha),
            set(pe.COLUNAS_FINANCEIRO),
        )


class TestLinhasDesempenho(unittest.TestCase):

    def setUp(self):

        self.metricas = md.MetricasDesempenhoIA(
            empresa_id="empresa-teste",
            provedor="gemini",
            modelo="modelo-a",
            total_chamadas=100,
            chamadas_sucesso=90,
            chamadas_erro=10,
            chamadas_duracao_valida=100,
            chamadas_dentro_meta=95,
            chamadas_acima_meta=5,
            duracao_media_ms=2500.0,
            duracao_minima_ms=500.0,
            duracao_maxima_ms=9000.0,
            p50_ms=2000.0,
            p90_ms=4000.0,
            p95_ms=5000.0,
            p99_ms=8000.0,
            duracao_media_sucesso_ms=2400.0,
            duracao_media_erro_ms=3400.0,
        )

    def test_converte_duracao_para_segundos(self):

        linha = pe.gerar_linha_desempenho(
            self.metricas,
            escopo="Consolidado",
        )

        self.assertEqual(
            linha["Tempo médio (s)"],
            2.5,
        )

    def test_preserva_percentis(self):

        linha = pe.gerar_linha_desempenho(
            self.metricas,
            escopo="Modelo",
        )

        esperados = {
            "P50 (s)": 2.0,
            "P90 (s)": 4.0,
            "P95 (s)": 5.0,
            "P99 (s)": 8.0,
        }

        for campo, esperado in esperados.items():

            with self.subTest(campo=campo):

                self.assertEqual(
                    linha[campo],
                    esperado,
                )

    def test_preserva_meta(self):

        linha = pe.gerar_linha_desempenho(
            self.metricas,
            escopo="Modelo",
        )

        self.assertEqual(
            linha["Meta (s)"],
            5.0,
        )

        self.assertEqual(
            linha["Dentro da meta (%)"],
            95.0,
        )

        self.assertEqual(
            linha["Acima da meta (%)"],
            5.0,
        )

    def test_preserva_taxa_sucesso(self):

        linha = pe.gerar_linha_desempenho(
            self.metricas,
            escopo="Modelo",
        )

        self.assertEqual(
            linha["Taxa de sucesso (%)"],
            90.0,
        )

    def test_sem_chamadas(self):

        metricas = md.MetricasDesempenhoIA(
            empresa_id="empresa-teste"
        )

        linha = pe.gerar_linha_desempenho(
            metricas,
            escopo="Consolidado",
        )

        for campo in (
            "Tempo médio (s)",
            "P95 (s)",
            "Taxa de sucesso (%)",
            "Dentro da meta (%)",
        ):

            with self.subTest(campo=campo):

                self.assertIsNone(linha[campo])

    def test_duracao_zero_conhecida(self):

        metricas = replace(
            self.metricas,
            duracao_minima_ms=0.0,
        )

        linha = pe.gerar_linha_desempenho(
            metricas,
            escopo="Modelo",
        )

        self.assertEqual(
            linha["Menor duração (s)"],
            0.0,
        )

    def test_linha_corresponde_as_colunas(self):

        linha = pe.gerar_linha_desempenho(
            self.metricas,
            escopo="Consolidado",
        )

        self.assertEqual(
            set(linha),
            set(pe.COLUNAS_DESEMPENHO),
        )


class TestConfiguracaoExportacao(unittest.TestCase):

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

        with patch.object(pe, "st") as streamlit:

            streamlit.checkbox.return_value = False

            resultado = (
                pe.selecionar_cotacao_exportacao(
                    "empresa-teste"
                )
            )

            self.assertEqual(
                resultado,
                (None, True),
            )

    def test_cotacao_valida_com_virgula(self):

        with patch.object(pe, "st") as streamlit:

            self.preparar_cotacao(
                streamlit,
                "5,50",
            )

            cotacao, valido = (
                pe.selecionar_cotacao_exportacao(
                    "empresa-teste"
                )
            )

            self.assertTrue(valido)

            self.assertEqual(
                cotacao.valor,
                Decimal("5.50"),
            )

    def test_cotacao_valida_com_ponto(self):

        with patch.object(pe, "st") as streamlit:

            self.preparar_cotacao(
                streamlit,
                "5.50",
            )

            cotacao, valido = (
                pe.selecionar_cotacao_exportacao(
                    "empresa-teste"
                )
            )

            self.assertTrue(valido)

            self.assertEqual(
                cotacao.valor,
                Decimal("5.50"),
            )

    def test_cotacao_vazia_bloqueia_exportacao(self):

        with patch.object(pe, "st") as streamlit:

            self.preparar_cotacao(
                streamlit,
                "",
            )

            resultado = (
                pe.selecionar_cotacao_exportacao(
                    "empresa-teste"
                )
            )

            self.assertEqual(
                resultado,
                (None, False),
            )

    def test_cotacao_invalida_bloqueia_exportacao(self):

        for valor in (
            "0",
            "-5",
            "abc",
            "NaN",
            "Infinity",
        ):

            with self.subTest(valor=valor):

                with patch.object(
                    pe,
                    "st",
                ) as streamlit:

                    self.preparar_cotacao(
                        streamlit,
                        valor,
                    )

                    resultado = (
                        pe.selecionar_cotacao_exportacao(
                            "empresa-teste"
                        )
                    )

                    self.assertEqual(
                        resultado,
                        (None, False),
                    )

                    streamlit.error.assert_called_once()

    def test_fonte_invalida_bloqueia_exportacao(self):

        with patch.object(pe, "st") as streamlit:

            self.preparar_cotacao(
                streamlit,
                "5,50",
                "",
            )

            resultado = (
                pe.selecionar_cotacao_exportacao(
                    "empresa-teste"
                )
            )

            self.assertEqual(
                resultado,
                (None, False),
            )

    def test_tarifa_historica_padrao(self):

        with patch.object(pe, "st") as streamlit:

            streamlit.checkbox.return_value = False

            self.assertIsNone(
                pe.selecionar_tarifa_exportacao(
                    "empresa-teste"
                )
            )

            streamlit.date_input.assert_not_called()

    def test_simulacao_tarifaria(self):

        with patch.object(pe, "st") as streamlit:

            streamlit.checkbox.return_value = True

            streamlit.date_input.return_value = (
                date(2026, 11, 27)
            )

            self.assertEqual(
                pe.selecionar_tarifa_exportacao(
                    "empresa-teste"
                ),
                date(2026, 11, 27),
            )

            streamlit.warning.assert_called_once()


class TestDownloadRelatorios(unittest.TestCase):

    def criar_arquivo(self, registros):

        return ex.gerar_arquivo_metricas_csv(
            registros,
            tipo_relatorio="geral",
            empresa="empresa-teste",
            periodo="todo_historico",
            colunas=["Consultas"],
            gerado_em=REFERENCIA,
        )

    def test_download_recebe_conteudo_original(self):

        arquivo = self.criar_arquivo(
            [{"Consultas": 10}]
        )

        with patch.object(pe, "st") as streamlit:

            preparar_colunas(streamlit)

            pe.renderizar_download_relatorio(
                arquivo,
                empresa_id="empresa-teste",
                tipo="geral",
            )

            argumentos = (
                streamlit.download_button
                .call_args.kwargs
            )

            self.assertEqual(
                argumentos["data"],
                arquivo.conteudo,
            )

            self.assertEqual(
                argumentos["file_name"],
                arquivo.nome_arquivo,
            )

            self.assertEqual(
                argumentos["mime"],
                arquivo.mime,
            )

    def test_chave_download_inclui_empresa_e_tipo(self):

        arquivo = self.criar_arquivo(
            [{"Consultas": 10}]
        )

        with patch.object(pe, "st") as streamlit:

            preparar_colunas(streamlit)

            pe.renderizar_download_relatorio(
                arquivo,
                empresa_id="empresa-teste",
                tipo="geral",
            )

            argumentos = (
                streamlit.download_button
                .call_args.kwargs
            )

            self.assertEqual(
                argumentos["key"],
                "download_metricas_empresa-teste_geral",
            )

    def test_download_relatorio_vazio(self):

        arquivo = self.criar_arquivo([])

        with patch.object(pe, "st") as streamlit:

            preparar_colunas(streamlit)

            pe.renderizar_download_relatorio(
                arquivo,
                empresa_id="empresa-teste",
                tipo="geral",
            )

            streamlit.info.assert_called_once()

            streamlit.download_button.assert_called_once()


class TestRenderizacaoExportacao(unittest.TestCase):

    def setUp(self):

        self.fabrica = MagicMock()

        self.empresa_id = "empresa-teste"

        self.periodo = pm.resolver_periodo(
            "todo_historico"
        )

    def renderizar(self):

        pe.renderizar_exportacao_metricas(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
        )

    def test_nao_gera_automaticamente(self):

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "gerar_relatorio_corporativo",
        ) as gerar:

            streamlit.selectbox.return_value = (
                "geral"
            )

            streamlit.button.return_value = False

            self.renderizar()

            gerar.assert_not_called()

    def test_gera_relatorio_geral_sob_demanda(self):

        arquivo = MagicMock()

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "gerar_relatorio_corporativo",
            return_value=arquivo,
        ) as gerar, patch.object(
            pe,
            "renderizar_download_relatorio",
        ) as download:

            streamlit.selectbox.return_value = (
                "geral"
            )

            streamlit.button.return_value = True

            self.renderizar()

            gerar.assert_called_once_with(
                self.fabrica,
                tipo="geral",
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                incluir_modelos=False,
                cotacao=None,
                data_referencia_tarifas=None,
                meta_ms=md.META_PADRAO_MS,
            )

            download.assert_called_once_with(
                arquivo,
                empresa_id=self.empresa_id,
                tipo="geral",
            )

    def test_relatorio_usuarios_exibe_aviso_privacidade(self):

        with patch.object(pe, "st") as streamlit:

            streamlit.selectbox.return_value = (
                "usuarios"
            )

            streamlit.button.return_value = False

            self.renderizar()

            streamlit.warning.assert_called_once()

            self.assertIn(
                "informações",
                streamlit.warning.call_args.args[0]
                .replace(
                    "indicadores individuais",
                    "informações individuais",
                ),
            )

    def test_tokens_com_detalhamento(self):

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "gerar_relatorio_corporativo",
        ) as gerar, patch.object(
            pe,
            "renderizar_download_relatorio",
        ):

            streamlit.selectbox.return_value = (
                "tokens"
            )

            streamlit.checkbox.return_value = True

            streamlit.button.return_value = True

            self.renderizar()

            self.assertTrue(
                gerar.call_args.kwargs[
                    "incluir_modelos"
                ]
            )

    def test_financeiro_com_cotacao_invalida(self):

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "selecionar_tarifa_exportacao",
            return_value=None,
        ), patch.object(
            pe,
            "selecionar_cotacao_exportacao",
            return_value=(None, False),
        ), patch.object(
            pe,
            "gerar_relatorio_corporativo",
        ) as gerar:

            streamlit.selectbox.return_value = (
                "financeiro"
            )

            streamlit.checkbox.return_value = True

            streamlit.button.return_value = True

            self.renderizar()

            gerar.assert_not_called()

            self.assertTrue(
                streamlit.button.call_args
                .kwargs["disabled"]
            )

    def test_financeiro_preserva_configuracao(self):

        cotacao = criar_cotacao()

        referencia = date(2026, 11, 27)

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "selecionar_tarifa_exportacao",
            return_value=referencia,
        ), patch.object(
            pe,
            "selecionar_cotacao_exportacao",
            return_value=(cotacao, True),
        ), patch.object(
            pe,
            "gerar_relatorio_corporativo",
        ) as gerar, patch.object(
            pe,
            "renderizar_download_relatorio",
        ):

            streamlit.selectbox.return_value = (
                "financeiro"
            )

            streamlit.checkbox.return_value = True

            streamlit.button.return_value = True

            self.renderizar()

            argumentos = gerar.call_args.kwargs

            self.assertEqual(
                argumentos["cotacao"],
                cotacao,
            )

            self.assertEqual(
                argumentos["data_referencia_tarifas"],
                referencia,
            )

    def test_desempenho_preserva_meta_personalizada(self):

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "gerar_relatorio_corporativo",
        ) as gerar, patch.object(
            pe,
            "renderizar_download_relatorio",
        ):

            streamlit.selectbox.return_value = (
                "desempenho"
            )

            streamlit.checkbox.return_value = True

            streamlit.number_input.return_value = 2.5

            streamlit.button.return_value = True

            self.renderizar()

            self.assertEqual(
                gerar.call_args.kwargs["meta_ms"],
                2500.0,
            )

    def test_desempenho_com_meta_invalida(self):

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "gerar_relatorio_corporativo",
        ) as gerar:

            streamlit.selectbox.return_value = (
                "desempenho"
            )

            streamlit.checkbox.return_value = True

            streamlit.number_input.return_value = 0

            streamlit.button.return_value = True

            self.renderizar()

            gerar.assert_not_called()

            streamlit.error.assert_called_once()

    def test_falha_nao_expoe_informacoes_internas(self):

        with patch.object(
            pe,
            "st",
        ) as streamlit, patch.object(
            pe,
            "gerar_relatorio_corporativo",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ), patch.object(
            pe,
            "renderizar_download_relatorio",
        ) as download:

            streamlit.selectbox.return_value = (
                "geral"
            )

            streamlit.button.return_value = True

            self.renderizar()

            streamlit.error.assert_called_once()

            self.assertNotIn(
                "Informacao interna sensivel",
                streamlit.error.call_args.args[0],
            )

            download.assert_not_called()


class TestIntegracaoRelatorios(unittest.TestCase):

    def setUp(self):

        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(self.engine)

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
            "Maria Silva",
            "maria@empresa.com",
        )

        self.outro_usuario_id = self.criar_usuario(
            self.outra_empresa_id,
            "Carlos Santos",
            "carlos@outraempresa.com",
        )

        self.periodo = pm.resolver_periodo(
            "todo_historico"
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
        nome,
        email,
        ativo=True,
    ):

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            usuario = Usuario(
                empresa_id=empresa_id,
                nome=nome,
                email=email,
                perfil="colaborador",
                ativo=ativo,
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
                REFERENCIA
                if data is None
                else data
            )

            sessao.flush()

    def gerar(self, tipo, **alteracoes):

        argumentos = {
            "tipo": tipo,
            "empresa_id": self.empresa_id,
            "periodo": self.periodo,
            "gerado_em": REFERENCIA,
        }

        argumentos.update(alteracoes)

        return pe.gerar_relatorio_corporativo(
            self.fabrica,
            **argumentos,
        )

    def test_todos_os_relatorios_sao_gerados(self):

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                arquivo = self.gerar(tipo)

                self.assertIsInstance(
                    arquivo,
                    ex.ArquivoMetricasCSV,
                )

                self.assertTrue(
                    arquivo.conteudo.startswith(
                        codecs.BOM_UTF8
                    )
                )

                self.assertTrue(
                    arquivo.nome_arquivo.endswith(
                        ".csv"
                    )
                )

    def test_todos_os_relatorios_respeitam_colunas(self):

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                arquivo = self.gerar(tipo)

                leitor = csv.reader(
                    io.StringIO(
                        arquivo.conteudo.decode(
                            "utf-8-sig"
                        )
                    ),
                    delimiter=";",
                )

                cabecalho = next(leitor)

                self.assertEqual(
                    cabecalho,
                    list(
                        pe.obter_colunas_relatorio(
                            tipo
                        )
                    ),
                )

    def test_relatorio_geral_sem_chamadas(self):

        linhas = ler_relatorio(
            self.gerar("geral")
        )

        self.assertEqual(
            len(linhas),
            1,
        )

        self.assertEqual(
            linhas[0]["Chamadas à IA"],
            "0",
        )

        self.assertEqual(
            linhas[0]["Total de tokens conhecidos"],
            "",
        )

    def test_relatorio_geral_com_chamada(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar("geral")
        )

        self.assertEqual(
            linhas[0]["Chamadas à IA"],
            "1",
        )

        self.assertEqual(
            linhas[0]["Total de tokens conhecidos"],
            "888",
        )

    def test_relatorio_identifica_empresa(self):

        linhas = ler_relatorio(
            self.gerar("geral")
        )

        self.assertEqual(
            linhas[0]["Empresa"],
            "Empresa Teste",
        )

        self.assertEqual(
            linhas[0]["Identificador da empresa"],
            "empresa-teste",
        )

    def test_relatorio_identifica_periodo(self):

        periodo = pm.resolver_periodo(
            "personalizado",
            data_inicio=date(2026, 11, 1),
            data_fim=date(2026, 11, 27),
        )

        linhas = ler_relatorio(
            self.gerar(
                "geral",
                periodo=periodo,
            )
        )

        self.assertEqual(
            linhas[0]["Data inicial"],
            "2026-11-01",
        )

        self.assertEqual(
            linhas[0]["Data final"],
            "2026-11-27",
        )

    def test_relatorio_identifica_data_geracao(self):

        linhas = ler_relatorio(
            self.gerar("geral")
        )

        self.assertEqual(
            linhas[0]["Gerado em UTC"],
            REFERENCIA.isoformat(),
        )

    def test_usuarios_respeitam_empresa(self):

        linhas = ler_relatorio(
            self.gerar("usuarios")
        )

        self.assertEqual(
            len(linhas),
            1,
        )

        self.assertEqual(
            linhas[0]["Nome"],
            "Maria Silva",
        )

        self.assertNotIn(
            "Carlos Santos",
            [
                item["Nome"]
                for item in linhas
            ],
        )

    def test_usuarios_inclui_inativos(self):

        self.criar_usuario(
            self.empresa_id,
            "João Inativo",
            "joao@empresa.com",
            ativo=False,
        )

        linhas = ler_relatorio(
            self.gerar("usuarios")
        )

        inativos = [
            item
            for item in linhas
            if item["Cadastro ativo"] == "Não"
        ]

        self.assertEqual(
            len(inativos),
            1,
        )

        self.assertEqual(
            inativos[0]["Nome"],
            "João Inativo",
        )

    def test_usuarios_sem_consultas(self):

        linhas = ler_relatorio(
            self.gerar("usuarios")
        )

        self.assertEqual(
            linhas[0]["Consultas"],
            "0",
        )

        self.assertEqual(
            linhas[0][
                "Taxa de respostas completas (%)"
            ],
            "",
        )

    def test_protege_nome_usuario_contra_formula(self):

        self.criar_usuario(
            self.empresa_id,
            "=1+1",
            "teste-formula@empresa.com",
        )

        linhas = ler_relatorio(
            self.gerar("usuarios")
        )

        nomes = [
            item["Nome"]
            for item in linhas
        ]

        self.assertIn(
            "'=1+1",
            nomes,
        )

    def test_empresa_sem_usuarios(self):

        empresa_id = self.criar_empresa(
            "Empresa Vazia",
            "empresa-vazia",
        )

        arquivo = self.gerar(
            "usuarios",
            empresa_id=empresa_id,
        )

        self.assertEqual(
            arquivo.quantidade_linhas,
            0,
        )

        self.assertFalse(
            arquivo.possui_registros
        )

    def test_tokens_consolidado_e_modelo(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar("tokens")
        )

        self.assertEqual(
            len(linhas),
            2,
        )

        self.assertEqual(
            linhas[0]["Escopo"],
            "Consolidado",
        )

        self.assertEqual(
            linhas[1]["Escopo"],
            "Modelo",
        )

        self.assertEqual(
            linhas[0]["Total de tokens conhecidos"],
            "888",
        )

        self.assertEqual(
            linhas[1]["Total de tokens conhecidos"],
            "888",
        )

    def test_tokens_sem_detalhamento(self):

        self.registrar()

        arquivo = self.gerar(
            "tokens",
            incluir_modelos=False,
        )

        self.assertEqual(
            arquivo.quantidade_linhas,
            1,
        )

    def test_tokens_preserva_cache_zero(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar("tokens")
        )

        self.assertEqual(
            linhas[0]["Tokens de cache conhecidos"],
            "0",
        )

    def test_tokens_preserva_cache_desconhecido(self):

        chamada = replace(
            self.chamada,
            consumo=replace(
                self.chamada.consumo,
                tokens_cache=None,
                tokens_pensamento=None,
            ),
        )

        self.registrar(chamada)

        linhas = ler_relatorio(
            self.gerar("tokens")
        )

        self.assertEqual(
            linhas[0]["Tokens de cache conhecidos"],
            "",
        )

        self.assertEqual(
            linhas[0]["Tokens de pensamento conhecidos"],
            "",
        )

        self.assertEqual(
            linhas[0]["Cobertura integral (%)"],
            "0,0",
        )

    def test_tokens_preserva_multiplos_modelos(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
            )
        )

        linhas = ler_relatorio(
            self.gerar("tokens")
        )

        self.assertEqual(
            len(linhas),
            3,
        )

        self.assertEqual(
            linhas[0]["Chamadas"],
            "2",
        )

    def test_financeiro_preserva_precisao_usd(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar("financeiro")
        )

        valor = Decimal(
            linhas[0]["Custo total USD"]
            .replace(",", ".")
        )

        self.assertEqual(
            valor,
            Decimal("0.0005062"),
        )

    def test_financeiro_converte_para_reais(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar(
                "financeiro",
                cotacao=criar_cotacao(),
            )
        )

        valor = Decimal(
            linhas[0]["Custo total BRL"]
            .replace(",", ".")
        )

        self.assertEqual(
            valor,
            Decimal("0.00278410"),
        )

    def test_financeiro_sem_conversao(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar("financeiro")
        )

        self.assertEqual(
            linhas[0]["Custo total BRL"],
            "",
        )

    def test_financeiro_preserva_tarifa_historica(self):

        self.registrar(
            data=datetime(
                2026, 11, 26, 23, 49,
                tzinfo=timezone.utc,
            )
        )

        linhas = ler_relatorio(
            self.gerar("financeiro")
        )

        self.assertEqual(
            linhas[0]["Custo total USD"],
            "",
        )

        self.assertEqual(
            linhas[0]["Chamadas sem tarifa"],
            "1",
        )

    def test_financeiro_simulacao_tarifaria(self):

        self.registrar(
            data=datetime(
                2026, 11, 26, 23, 49,
                tzinfo=timezone.utc,
            )
        )

        linhas = ler_relatorio(
            self.gerar(
                "financeiro",
                data_referencia_tarifas=date(
                    2026, 11, 27
                ),
            )
        )

        self.assertEqual(
            linhas[0]["Simulação tarifária"],
            "Sim",
        )

        self.assertEqual(
            Decimal(
                linhas[0]["Custo total USD"]
                .replace(",", ".")
            ),
            Decimal("0.0005062"),
        )

    def test_financeiro_com_metadados_incompletos(self):

        self.registrar(
            replace(
                self.chamada,
                consumo=replace(
                    self.chamada.consumo,
                    tokens_cache=None,
                ),
            )
        )

        linhas = ler_relatorio(
            self.gerar("financeiro")
        )

        self.assertEqual(
            linhas[0]["Custo total USD"],
            "",
        )

        self.assertEqual(
            linhas[0]["Custos indeterminados"],
            "1",
        )

    def test_financeiro_sem_detalhamento(self):

        self.registrar()

        arquivo = self.gerar(
            "financeiro",
            incluir_modelos=False,
        )

        self.assertEqual(
            arquivo.quantidade_linhas,
            1,
        )

    def test_desempenho_preserva_primeira_chamada(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar("desempenho")
        )

        self.assertEqual(
            linhas[0]["Tempo médio (s)"],
            "2,598",
        )

        self.assertEqual(
            linhas[0]["P95 (s)"],
            "2,598",
        )

    def test_desempenho_meta_personalizada(self):

        self.registrar()

        linhas = ler_relatorio(
            self.gerar(
                "desempenho",
                meta_ms=2000,
            )
        )

        self.assertEqual(
            linhas[0]["Chamadas acima da meta"],
            "1",
        )

        self.assertEqual(
            linhas[0]["Chamadas dentro da meta"],
            "0",
        )

    def test_desempenho_sem_detalhamento(self):

        self.registrar()

        arquivo = self.gerar(
            "desempenho",
            incluir_modelos=False,
        )

        self.assertEqual(
            arquivo.quantidade_linhas,
            1,
        )

    def test_isolamento_empresarial_em_todos_relatorios(self):

        self.registrar()

        self.registrar(
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        for tipo in pe.TIPOS_RELATORIOS:

            with self.subTest(tipo=tipo):

                arquivo = self.gerar(tipo)

                texto = arquivo.conteudo.decode(
                    "utf-8-sig"
                )

                self.assertNotIn(
                    "Outra Empresa",
                    texto,
                )

                self.assertNotIn(
                    "carlos@outraempresa.com",
                    texto,
                )

                linhas = ler_relatorio(arquivo)

                if tipo == "geral":

                    self.assertEqual(
                        linhas[0]["Chamadas à IA"],
                        "1",
                    )

                elif tipo != "usuarios":

                    self.assertEqual(
                        linhas[0]["Chamadas"],
                        "1",
                    )

    def test_filtro_periodo_em_todos_relatorios_ia(self):

        self.registrar()

        periodo = pm.resolver_periodo(
            "ontem",
            referencia=REFERENCIA,
        )

        for tipo in (
            "geral",
            "tokens",
            "financeiro",
            "desempenho",
        ):

            with self.subTest(tipo=tipo):

                linhas = ler_relatorio(
                    self.gerar(
                        tipo,
                        periodo=periodo,
                    )
                )

                campo = (
                    "Chamadas à IA"
                    if tipo == "geral"
                    else "Chamadas"
                )

                self.assertEqual(
                    linhas[0][campo],
                    "0",
                )

    def test_rejeita_empresa_inexistente(self):

        with self.assertRaises(ValueError):

            self.gerar(
                "geral",
                empresa_id="inexistente",
            )

    def test_rejeita_tipo_inexistente(self):

        with self.assertRaises(
            pe.ErroPainelExportacaoMetricas
        ):

            self.gerar("inexistente")

    def test_exportacao_nao_modifica_chamadas(self):

        from sqlalchemy import func, select
        from modelos import RegistroUtilizacaoIA

        self.registrar()

        def contar():

            with self.fabrica() as sessao:

                return sessao.scalar(
                    select(func.count())
                    .select_from(
                        RegistroUtilizacaoIA
                    )
                )

        antes = contar()

        for tipo in pe.TIPOS_RELATORIOS:

            self.gerar(tipo)

        depois = contar()

        self.assertEqual(
            antes,
            depois,
        )

    def test_nome_arquivo_identifica_contexto(self):

        arquivo = self.gerar("tokens")

        self.assertIn(
            "tokens",
            arquivo.nome_arquivo,
        )

        self.assertIn(
            "empresa-teste",
            arquivo.nome_arquivo,
        )

        self.assertIn(
            "todo_historico",
            arquivo.nome_arquivo,
        )

        self.assertIn(
            "20261127_153000_utc",
            arquivo.nome_arquivo,
        )


if __name__ == "__main__":
    unittest.main()