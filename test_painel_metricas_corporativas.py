import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import banco
import painel_metricas_corporativas as pmc
import periodos_metricas as pm
from modelos import Empresa


class TestFormatacaoPainelMetricas(unittest.TestCase):

    def test_formata_numero_zero(self):
        self.assertEqual(
            pmc.formatar_inteiro(0),
            "0",
        )

    def test_formata_numero_inteiro(self):
        self.assertEqual(
            pmc.formatar_inteiro(1000),
            "1.000",
        )

    def test_formata_numero_milionario(self):
        self.assertEqual(
            pmc.formatar_inteiro(1234567),
            "1.234.567",
        )

    def test_formata_numero_negativo(self):
        self.assertEqual(
            pmc.formatar_inteiro(-1500),
            "-1.500",
        )

    def test_formata_percentual_zero(self):
        self.assertEqual(
            pmc.formatar_percentual(0),
            "0,00%",
        )

    def test_formata_percentual_cem(self):
        self.assertEqual(
            pmc.formatar_percentual(100),
            "100,00%",
        )

    def test_formata_percentual_decimal(self):
        self.assertEqual(
            pmc.formatar_percentual(96.25),
            "96,25%",
        )

    def test_arredonda_percentual(self):
        self.assertEqual(
            pmc.formatar_percentual(12.3456),
            "12,35%",
        )


class TestEstruturaPainelMetricas(unittest.TestCase):

    def setUp(self):
        self.empresa = SimpleNamespace(
            id="empresa-teste",
            nome="Empresa Teste",
        )
        self.fabrica = MagicMock()
        self.periodo = pm.resolver_periodo(
            "personalizado",
            data_inicio=date(2026, 11, 1),
            data_fim=date(2026, 11, 27),
        )

    def test_possui_seis_secoes(self):
        self.assertEqual(
            len(pmc.SECOES_METRICAS),
            6,
        )

    def test_secoes_nao_duplicadas(self):
        self.assertEqual(
            len(pmc.SECOES_METRICAS),
            len(set(pmc.SECOES_METRICAS)),
        )

    def test_secoes_esperadas(self):
        esperadas = (
            "Visão geral",
            "Usuários",
            "Tokens e modelos",
            "Custos financeiros",
            "Desempenho",
            "Exportação",
        )
        self.assertEqual(
            pmc.SECOES_METRICAS,
            esperadas,
        )

    def test_periodo_padrao(self):
        self.assertEqual(
            pmc.PERIODO_PADRAO,
            "ultimos_30_dias",
        )

    def test_descreve_todo_historico(self):
        periodo = pm.resolver_periodo(
            "todo_historico"
        )
        self.assertEqual(
            pmc.descrever_periodo(periodo),
            "Todo o histórico disponível",
        )

    def test_descreve_periodo_personalizado(self):
        descricao = pmc.descrever_periodo(
            self.periodo
        )
        self.assertIn(
            "01/11/2026",
            descricao,
        )
        self.assertIn(
            "27/11/2026",
            descricao,
        )
        self.assertIn(
            "27 dia(s)",
            descricao,
        )

    def test_painel_sem_empresa(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "selecionar_periodo_metricas",
        ) as selecionar:
            pmc.renderizar_painel_metricas(
                self.fabrica,
                None,
            )
            streamlit.info.assert_called_once()
            selecionar.assert_not_called()

    def test_painel_com_periodo_invalido(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "selecionar_periodo_metricas",
            return_value=None,
        ):
            pmc.renderizar_painel_metricas(
                self.fabrica,
                self.empresa,
            )
            streamlit.radio.assert_not_called()

    def test_painel_renderiza_visao_geral(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "selecionar_periodo_metricas",
            return_value=self.periodo,
        ), patch.object(
            pmc,
            "renderizar_visao_geral",
        ) as renderizar:
            streamlit.radio.return_value = (
                "Visão geral"
            )
            pmc.renderizar_painel_metricas(
                self.fabrica,
                self.empresa,
            )
            renderizar.assert_called_once_with(
                self.fabrica,
                empresa_id=self.empresa.id,
                periodo=self.periodo,
            )

    def test_painel_renderiza_apenas_secao_selecionada(self):
        from contextlib import ExitStack

        destinos = {
            "Visão geral": (pmc, "renderizar_visao_geral"),
            "Usuários": (pmc.pmu, "renderizar_metricas_usuarios"),
            "Tokens e modelos": (pmc.pmt, "renderizar_metricas_tokens"),
            "Custos financeiros": (pmc.pmcusto, "renderizar_metricas_custos"),
            "Desempenho": (pmc.pmd, "renderizar_metricas_desempenho"),
            "Exportação": (pmc.pem, "renderizar_exportacao_metricas"),
        }
        for secao in destinos:
            with self.subTest(secao=secao), ExitStack() as pilha:
                streamlit = pilha.enter_context(patch.object(pmc, "st"))
                pilha.enter_context(patch.object(
                    pmc, "selecionar_periodo_metricas", return_value=self.periodo
                ))
                renderizadores = {
                    nome: pilha.enter_context(patch.object(modulo, funcao))
                    for nome, (modulo, funcao) in destinos.items()
                }
                streamlit.radio.return_value = secao
                pmc.renderizar_painel_metricas(self.fabrica, self.empresa)
                for nome, renderizar in renderizadores.items():
                    if nome == secao:
                        renderizar.assert_called_once_with(
                            self.fabrica,
                            empresa_id=self.empresa.id,
                            periodo=self.periodo,
                        )
                    else:
                        renderizar.assert_not_called()
                streamlit.error.assert_not_called()

    def test_secao_invalida_exibe_erro(self):
        with patch.object(pmc, "st") as streamlit, patch.object(
            pmc, "selecionar_periodo_metricas", return_value=self.periodo
        ), patch.object(pmc, "renderizar_visao_geral") as geral:
            streamlit.radio.return_value = "Inexistente"
            pmc.renderizar_painel_metricas(self.fabrica, self.empresa)
            streamlit.error.assert_called_once_with("Seção de indicadores inválida.")
            geral.assert_not_called()

    def test_chave_secao_inclui_empresa(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "selecionar_periodo_metricas",
            return_value=self.periodo,
        ), patch.object(
            pmc,
            "renderizar_visao_geral",
        ):
            streamlit.radio.return_value = (
                "Visão geral"
            )
            pmc.renderizar_painel_metricas(
                self.fabrica,
                self.empresa,
            )
            argumentos = (
                streamlit.radio.call_args.kwargs
            )
            self.assertEqual(
                argumentos["key"],
                "metricas_secao_empresa-teste",
            )


class TestFiltrosPainelMetricas(unittest.TestCase):

    def setUp(self):
        self.empresa_id = "empresa-teste"

    def test_seleciona_periodo_padrao(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "ultimos_30_dias"
            )
            periodo = (
                pmc.selecionar_periodo_metricas(
                    self.empresa_id
                )
            )
            self.assertEqual(
                periodo.identificador,
                "ultimos_30_dias",
            )

    def test_seleciona_todo_historico(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "todo_historico"
            )
            periodo = (
                pmc.selecionar_periodo_metricas(
                    self.empresa_id
                )
            )
            self.assertEqual(
                periodo.identificador,
                "todo_historico",
            )
            self.assertIsNone(
                periodo.data_inicio
            )
            self.assertIsNone(
                periodo.data_fim
            )

    def test_seleciona_ultimos_sete_dias(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "ultimos_7_dias"
            )
            periodo = (
                pmc.selecionar_periodo_metricas(
                    self.empresa_id
                )
            )
            self.assertEqual(
                periodo.identificador,
                "ultimos_7_dias",
            )

    def test_periodo_personalizado(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "personalizado"
            )
            streamlit.columns.return_value = (
                MagicMock(),
                MagicMock(),
            )
            streamlit.date_input.side_effect = (
                date(2026, 11, 1),
                date(2026, 11, 27),
            )
            periodo = (
                pmc.selecionar_periodo_metricas(
                    self.empresa_id
                )
            )
            self.assertEqual(
                periodo.identificador,
                "personalizado",
            )
            self.assertEqual(
                periodo.data_inicio,
                date(2026, 11, 1),
            )
            self.assertEqual(
                periodo.data_fim,
                date(2026, 11, 27),
            )

    def test_periodo_personalizado_invertido(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "personalizado"
            )
            streamlit.columns.return_value = (
                MagicMock(),
                MagicMock(),
            )
            streamlit.date_input.side_effect = (
                date(2026, 11, 27),
                date(2026, 11, 1),
            )
            periodo = (
                pmc.selecionar_periodo_metricas(
                    self.empresa_id
                )
            )
            self.assertIsNone(periodo)
            streamlit.error.assert_called_once()

    def test_chave_periodo_inclui_empresa(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "ultimos_30_dias"
            )
            pmc.selecionar_periodo_metricas(
                self.empresa_id
            )
            argumentos = (
                streamlit.selectbox.call_args.kwargs
            )
            self.assertEqual(
                argumentos["key"],
                "metricas_periodo_empresa-teste",
            )

    def test_periodo_padrao_existe_nas_opcoes(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "ultimos_30_dias"
            )
            pmc.selecionar_periodo_metricas(
                self.empresa_id
            )
            argumentos = (
                streamlit.selectbox.call_args.kwargs
            )
            opcoes = argumentos["options"]
            indice = argumentos["index"]
            self.assertEqual(
                opcoes[indice],
                pmc.PERIODO_PADRAO,
            )

    def test_rotulos_dos_periodos(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.selectbox.return_value = (
                "ultimos_30_dias"
            )
            pmc.selecionar_periodo_metricas(
                self.empresa_id
            )
            argumentos = (
                streamlit.selectbox.call_args.kwargs
            )
            formatar = argumentos["format_func"]
            for opcao in argumentos["options"]:
                with self.subTest(opcao=opcao):
                    rotulo = formatar(opcao)
                    self.assertIsInstance(
                        rotulo,
                        str,
                    )
                    self.assertTrue(
                        rotulo.strip()
                    )


class TestVisaoGeralPainelMetricas(unittest.TestCase):

    def setUp(self):
        self.fabrica = MagicMock()
        self.empresa_id = "empresa-teste"
        self.periodo = pm.resolver_periodo(
            "todo_historico"
        )
        self.dados = {
            "empresa": {
                "total_consultas": 100,
                "usuarios_ativos": 10,
                "taxa_sucesso": 80.0,
                "consultas_respondidas": 80,
                "consultas_sem_evidencia": 10,
                "erros_consulta": 5,
                "total_eventos": 150,
                "total_logins": 30,
                "total_logouts": 20,
            },
            "utilizacao": {
                "total_chamadas": 90,
                "chamadas_sucesso": 85,
                "chamadas_erro": 5,
                "taxa_sucesso": 94.44,
            },
        }

    def preparar_streamlit(self, streamlit):
        streamlit.columns.side_effect = (
            lambda quantidade: tuple(
                MagicMock()
                for _ in range(quantidade)
            )
        )

    def test_carrega_visao_geral(self):
        sessao = MagicMock()
        metricas_empresa = MagicMock()
        metricas_utilizacao = MagicMock()
        with patch.object(
            pmc.banco,
            "abrir_sessao",
        ) as abrir, patch.object(
            pmc.mc,
            "gerar_metricas_empresa",
            return_value=metricas_empresa,
        ) as gerar_empresa, patch.object(
            pmc.mc,
            "metricas_para_dicionario",
            return_value=self.dados["empresa"],
        ), patch.object(
            pmc.mu,
            "gerar_metricas_utilizacao_ia",
            return_value=metricas_utilizacao,
        ) as gerar_utilizacao, patch.object(
            pmc.mu,
            "metricas_utilizacao_para_dicionario",
            return_value=self.dados["utilizacao"],
        ):
            abrir.return_value.__enter__.return_value = (
                sessao
            )
            resultado = pmc.carregar_visao_geral(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )
            self.assertEqual(
                resultado,
                self.dados,
            )
            gerar_empresa.assert_called_once_with(
                sessao,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )
            gerar_utilizacao.assert_called_once_with(
                sessao,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

    def test_renderiza_indicadores_gerais(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_visao_geral",
            return_value=self.dados,
        ):
            self.preparar_streamlit(
                streamlit
            )
            pmc.renderizar_visao_geral(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )
            streamlit.error.assert_not_called()
            streamlit.bar_chart.assert_called_once()
            self.assertEqual(
                streamlit.columns.call_count,
                4,
            )

    def test_distribuicao_das_consultas(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_visao_geral",
            return_value=self.dados,
        ):
            self.preparar_streamlit(
                streamlit
            )
            pmc.renderizar_visao_geral(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )
            distribuicao = (
                streamlit.bar_chart.call_args.args[0]
            )
            quantidades = {
                item["Resultado"]: item["Quantidade"]
                for item in distribuicao
            }
            self.assertEqual(
                quantidades["Respondidas"],
                80,
            )
            self.assertEqual(
                quantidades["Sem evidência"],
                10,
            )
            self.assertEqual(
                quantidades["Erros"],
                5,
            )
            self.assertEqual(
                quantidades["Outros resultados"],
                5,
            )
            self.assertEqual(
                sum(quantidades.values()),
                100,
            )

    def test_painel_sem_consultas(self):
        self.dados["empresa"].update({
            "total_consultas": 0,
            "usuarios_ativos": 0,
            "taxa_sucesso": 0,
            "consultas_respondidas": 0,
            "consultas_sem_evidencia": 0,
            "erros_consulta": 0,
        })
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_visao_geral",
            return_value=self.dados,
        ):
            self.preparar_streamlit(
                streamlit
            )
            pmc.renderizar_visao_geral(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )
            streamlit.info.assert_called_once()
            streamlit.bar_chart.assert_not_called()

    def test_painel_sem_chamadas_ia(self):
        self.dados["utilizacao"] = {
            "total_chamadas": 0,
            "chamadas_sucesso": 0,
            "chamadas_erro": 0,
            "taxa_sucesso": 0,
        }
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_visao_geral",
            return_value=self.dados,
        ):
            self.preparar_streamlit(
                streamlit
            )
            pmc.renderizar_visao_geral(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )
            streamlit.error.assert_not_called()

    def test_trata_falha_de_carregamento(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit, patch.object(
            pmc,
            "carregar_visao_geral",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ):
            pmc.renderizar_visao_geral(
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
            streamlit.columns.assert_not_called()


class TestIntegracaoRealPainelMetricas(
    unittest.TestCase
):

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
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            empresa = Empresa(
                nome="Empresa Teste",
                slug="empresa-teste",
            )
            sessao.add(empresa)
            sessao.flush()
            self.empresa_id = empresa.id
        self.periodo = pm.resolver_periodo(
            "todo_historico"
        )

    def tearDown(self):
        self.engine.dispose()

    def test_carrega_metricas_do_banco(self):
        dados = pmc.carregar_visao_geral(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
        )
        self.assertIn(
            "empresa",
            dados,
        )
        self.assertIn(
            "utilizacao",
            dados,
        )
        self.assertEqual(
            dados["empresa"]["total_consultas"],
            0,
        )
        self.assertEqual(
            dados["utilizacao"]["total_chamadas"],
            0,
        )

    def test_contrato_metricas_empresa(self):
        dados = pmc.carregar_visao_geral(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
        )
        campos_necessarios = {
            "total_consultas",
            "usuarios_ativos",
            "taxa_sucesso",
            "consultas_respondidas",
            "consultas_sem_evidencia",
            "erros_consulta",
            "total_eventos",
            "total_logins",
            "total_logouts",
        }
        campos_disponiveis = set(
            dados["empresa"]
        )
        self.assertTrue(
            campos_necessarios.issubset(
                campos_disponiveis
            ),
            msg=(
                "Campos ausentes nas metricas: "
                + str(
                    campos_necessarios
                    - campos_disponiveis
                )
            ),
        )

    def test_contrato_metricas_utilizacao(self):
        dados = pmc.carregar_visao_geral(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
        )
        campos_necessarios = {
            "total_chamadas",
            "chamadas_sucesso",
            "chamadas_erro",
            "taxa_sucesso",
        }
        campos_disponiveis = set(
            dados["utilizacao"]
        )
        self.assertTrue(
            campos_necessarios.issubset(
                campos_disponiveis
            ),
            msg=(
                "Campos ausentes na utilizacao: "
                + str(
                    campos_necessarios
                    - campos_disponiveis
                )
            ),
        )

    def test_renderiza_dados_reais_do_banco(self):
        with patch.object(
            pmc,
            "st",
        ) as streamlit:
            streamlit.columns.side_effect = (
                lambda quantidade: tuple(
                    MagicMock()
                    for _ in range(quantidade)
                )
            )
            pmc.renderizar_visao_geral(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )
            streamlit.error.assert_not_called()
            streamlit.info.assert_called_once()

    def test_rejeita_empresa_inexistente(self):
        with self.assertRaises(ValueError):
            pmc.carregar_visao_geral(
                self.fabrica,
                empresa_id="empresa-inexistente",
                periodo=self.periodo,
            )


if __name__ == "__main__":
    unittest.main()
