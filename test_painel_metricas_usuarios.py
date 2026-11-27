import unittest

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import banco
import painel_metricas_usuarios as pmu
import periodos_metricas as pm
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu

from modelos import Empresa, Usuario


def criar_usuario_teste(
    usuario_id="usuario-1",
    nome="Maria Silva",
    email="maria@empresa.com",
    perfil="colaborador",
    ativo=True,
    consultas=10,
    **alteracoes,
):

    dados = {
        "usuario_id": usuario_id,
        "empresa_id": "empresa-teste",
        "nome": nome,
        "email": email,
        "perfil": perfil,
        "ativo": ativo,
        "total_consultas": consultas,
        "consultas_respondidas": consultas,
        "consultas_sem_evidencia": 0,
        "erros_consulta": 0,
        "consultas_com_ia": consultas,
        "consultas_sem_ia": 0,
        "consultas_uso_ia_desconhecido": 0,
        "total_logins": 2,
        "total_logouts": 1,
        "taxa_sucesso": (
            100.0 if consultas > 0 else 0.0
        ),
        "ultima_atividade": (
            "2026-11-27T15:30:00+00:00"
        ),
        "periodo": None,
    }

    dados.update(alteracoes)

    return dados


class TestFormatacaoUsuarios(unittest.TestCase):

    def test_formata_inteiro_zero(self):

        self.assertEqual(
            pmu.formatar_inteiro(0),
            "0",
        )

    def test_formata_inteiro_milhar(self):

        self.assertEqual(
            pmu.formatar_inteiro(1250),
            "1.250",
        )

    def test_formata_inteiro_milhao(self):

        self.assertEqual(
            pmu.formatar_inteiro(1500000),
            "1.500.000",
        )

    def test_formata_percentual(self):

        self.assertEqual(
            pmu.formatar_percentual(85.25),
            "85,25%",
        )

    def test_formata_percentual_zero(self):

        self.assertEqual(
            pmu.formatar_percentual(0),
            "0,00%",
        )

    def test_formata_perfil_administrador(self):

        self.assertEqual(
            pmu.formatar_perfil("administrador"),
            "Administrador",
        )

    def test_formata_perfil_gestor(self):

        self.assertEqual(
            pmu.formatar_perfil("gestor"),
            "Gestor",
        )

    def test_formata_perfil_colaborador(self):

        self.assertEqual(
            pmu.formatar_perfil("colaborador"),
            "Colaborador",
        )

    def test_preserva_perfil_desconhecido(self):

        self.assertEqual(
            pmu.formatar_perfil("novo-perfil"),
            "novo-perfil",
        )

    def test_formata_atividade_utc(self):

        self.assertEqual(
            pmu.formatar_ultima_atividade(
                "2026-11-27T15:30:00+00:00"
            ),
            "27/11/2026 às 12:30",
        )

    def test_formata_atividade_sem_timezone(self):

        self.assertEqual(
            pmu.formatar_ultima_atividade(
                "2026-11-27T15:30:00"
            ),
            "27/11/2026 às 12:30",
        )

    def test_formata_atividade_com_mudanca_dia(self):

        self.assertEqual(
            pmu.formatar_ultima_atividade(
                "2026-11-27T01:00:00+00:00"
            ),
            "26/11/2026 às 22:00",
        )

    def test_formata_atividade_horario_brasilia(self):

        self.assertEqual(
            pmu.formatar_ultima_atividade(
                "2026-11-27T12:30:00-03:00"
            ),
            "27/11/2026 às 12:30",
        )

    def test_usuario_sem_atividade(self):

        self.assertEqual(
            pmu.formatar_ultima_atividade(None),
            "Sem atividade",
        )

    def test_data_invalida(self):

        self.assertEqual(
            pmu.formatar_ultima_atividade(
                "data-invalida"
            ),
            "Data indisponível",
        )


class TestResumoUsuarios(unittest.TestCase):

    def setUp(self):

        self.usuarios = [

            criar_usuario_teste(
                usuario_id="1",
                nome="Maria",
                consultas=20,
            ),

            criar_usuario_teste(
                usuario_id="2",
                nome="João",
                consultas=10,
            ),

            criar_usuario_teste(
                usuario_id="3",
                nome="Ana",
                consultas=0,
            ),

            criar_usuario_teste(
                usuario_id="4",
                nome="Pedro",
                consultas=5,
                ativo=False,
            ),

            criar_usuario_teste(
                usuario_id="5",
                nome="Lucas",
                consultas=0,
                ativo=False,
            ),
        ]

    def test_total_usuarios(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["total_usuarios"],
            5,
        )

    def test_usuarios_ativos(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["usuarios_ativos"],
            3,
        )

    def test_usuarios_inativos(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["usuarios_inativos"],
            2,
        )

    def test_usuarios_com_consultas(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["usuarios_com_consultas"],
            3,
        )

    def test_usuarios_sem_consultas(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["usuarios_sem_consultas"],
            2,
        )

    def test_ativos_com_consultas(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["ativos_com_consultas"],
            2,
        )

    def test_ativos_sem_consultas(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["ativos_sem_consultas"],
            1,
        )

    def test_taxa_adocao(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertAlmostEqual(
            resumo["taxa_adocao"],
            66.67,
            places=2,
        )

    def test_total_consultas(self):

        resumo = pmu.resumir_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resumo["total_consultas"],
            35,
        )

    def test_empresa_sem_usuarios(self):

        resumo = pmu.resumir_metricas_usuarios(
            []
        )

        self.assertTrue(
            all(
                valor == 0
                for valor in resumo.values()
            )
        )

    def test_adocao_sem_usuarios_ativos(self):

        usuarios = [
            criar_usuario_teste(
                ativo=False,
                consultas=100,
            )
        ]

        resumo = pmu.resumir_metricas_usuarios(
            usuarios
        )

        self.assertEqual(
            resumo["taxa_adocao"],
            0,
        )

        self.assertEqual(
            resumo["usuarios_com_consultas"],
            1,
        )

    def test_adocao_integral(self):

        usuarios = [

            criar_usuario_teste(
                usuario_id=str(indice),
                consultas=10,
            )

            for indice in range(5)
        ]

        resumo = pmu.resumir_metricas_usuarios(
            usuarios
        )

        self.assertEqual(
            resumo["taxa_adocao"],
            100.0,
        )

    def test_usuarios_inativos_nao_inflam_adocao(self):

        usuarios = [

            criar_usuario_teste(
                usuario_id="1",
                ativo=True,
                consultas=0,
            ),

            criar_usuario_teste(
                usuario_id="2",
                ativo=False,
                consultas=100,
            ),
        ]

        resumo = pmu.resumir_metricas_usuarios(
            usuarios
        )

        self.assertEqual(
            resumo["taxa_adocao"],
            0.0,
        )


class TestFiltrosUsuarios(unittest.TestCase):

    def setUp(self):

        self.usuarios = [

            criar_usuario_teste(
                usuario_id="1",
                nome="Maria Silva",
                email="maria@empresa.com",
                perfil="administrador",
                consultas=20,
            ),

            criar_usuario_teste(
                usuario_id="2",
                nome="João Santos",
                email="joao@empresa.com",
                perfil="gestor",
                consultas=10,
            ),

            criar_usuario_teste(
                usuario_id="3",
                nome="Ana Oliveira",
                email="ana@empresa.com",
                perfil="colaborador",
                consultas=5,
                ativo=False,
            ),
        ]

    def test_sem_filtros(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resultado,
            self.usuarios,
        )

    def test_filtro_administrador(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            perfil="administrador",
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0]["nome"],
            "Maria Silva",
        )

    def test_filtro_gestor(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            perfil="gestor",
        )

        self.assertEqual(
            resultado[0]["nome"],
            "João Santos",
        )

    def test_filtro_colaborador(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            perfil="colaborador",
        )

        self.assertEqual(
            resultado[0]["nome"],
            "Ana Oliveira",
        )

    def test_filtro_ativos(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            situacao="Ativos",
        )

        self.assertEqual(
            len(resultado),
            2,
        )

        self.assertTrue(
            all(
                usuario["ativo"]
                for usuario in resultado
            )
        )

    def test_filtro_inativos(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            situacao="Inativos",
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertFalse(
            resultado[0]["ativo"]
        )

    def test_pesquisa_nome(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            pesquisa="Maria",
        )

        self.assertEqual(
            resultado[0]["usuario_id"],
            "1",
        )

    def test_pesquisa_email(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            pesquisa="joao@empresa.com",
        )

        self.assertEqual(
            resultado[0]["usuario_id"],
            "2",
        )

    def test_pesquisa_case_insensitive(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            pesquisa="MARIA SILVA",
        )

        self.assertEqual(
            len(resultado),
            1,
        )

    def test_pesquisa_remove_espacos(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            pesquisa="  Maria  ",
        )

        self.assertEqual(
            len(resultado),
            1,
        )

    def test_pesquisa_sem_resultados(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            pesquisa="inexistente",
        )

        self.assertEqual(
            resultado,
            [],
        )

    def test_combina_filtros(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            perfil="gestor",
            situacao="Ativos",
            pesquisa="João",
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0]["usuario_id"],
            "2",
        )

    def test_filtros_incompativeis(self):

        resultado = pmu.filtrar_metricas_usuarios(
            self.usuarios,
            perfil="colaborador",
            situacao="Ativos",
        )

        self.assertEqual(
            resultado,
            [],
        )

    def test_rejeita_situacao_invalida(self):

        with self.assertRaises(ValueError):

            pmu.filtrar_metricas_usuarios(
                self.usuarios,
                situacao="Desconhecido",
            )

    def test_filtros_preservam_lista_original(self):

        original = list(self.usuarios)

        pmu.filtrar_metricas_usuarios(
            self.usuarios,
            situacao="Ativos",
        )

        self.assertEqual(
            self.usuarios,
            original,
        )


class TestRankingUsuarios(unittest.TestCase):

    def setUp(self):

        self.usuarios = [

            criar_usuario_teste(
                usuario_id="1",
                nome="Maria",
                consultas=10,
            ),

            criar_usuario_teste(
                usuario_id="2",
                nome="João",
                consultas=50,
            ),

            criar_usuario_teste(
                usuario_id="3",
                nome="Ana",
                consultas=25,
            ),

            criar_usuario_teste(
                usuario_id="4",
                nome="Pedro",
                consultas=0,
            ),
        ]

    def test_ordena_por_consultas(self):

        resultado = (
            pmu.ordenar_usuarios_por_consultas(
                self.usuarios
            )
        )

        self.assertEqual(

            [
                usuario["total_consultas"]
                for usuario in resultado
            ],

            [50, 25, 10, 0],
        )

    def test_ranking_exclui_sem_consultas(self):

        resultado = pmu.gerar_ranking_usuarios(
            self.usuarios
        )

        self.assertEqual(
            len(resultado),
            3,
        )

    def test_primeiro_colocado(self):

        resultado = pmu.gerar_ranking_usuarios(
            self.usuarios
        )

        self.assertEqual(
            resultado[0]["nome"],
            "João",
        )

    def test_limite_personalizado(self):

        resultado = pmu.gerar_ranking_usuarios(
            self.usuarios,
            limite=2,
        )

        self.assertEqual(
            len(resultado),
            2,
        )

    def test_limite_padrao_dez_usuarios(self):

        usuarios = [

            criar_usuario_teste(
                usuario_id=str(indice),
                nome=f"Usuario {indice}",
                consultas=indice + 1,
            )

            for indice in range(20)
        ]

        resultado = pmu.gerar_ranking_usuarios(
            usuarios
        )

        self.assertEqual(
            len(resultado),
            10,
        )

        self.assertEqual(
            resultado[0]["total_consultas"],
            20,
        )

    def test_desempate_por_nome(self):

        usuarios = [

            criar_usuario_teste(
                usuario_id="1",
                nome="Pedro",
                consultas=10,
            ),

            criar_usuario_teste(
                usuario_id="2",
                nome="Ana",
                consultas=10,
            ),
        ]

        resultado = pmu.gerar_ranking_usuarios(
            usuarios
        )

        self.assertEqual(
            resultado[0]["nome"],
            "Ana",
        )

    def test_desempate_por_id(self):

        usuarios = [

            criar_usuario_teste(
                usuario_id="2",
                nome="Maria",
                consultas=10,
            ),

            criar_usuario_teste(
                usuario_id="1",
                nome="Maria",
                consultas=10,
            ),
        ]

        resultado = pmu.gerar_ranking_usuarios(
            usuarios
        )

        self.assertEqual(
            resultado[0]["usuario_id"],
            "1",
        )

    def test_ranking_vazio(self):

        self.assertEqual(
            pmu.gerar_ranking_usuarios([]),
            [],
        )

    def test_ranking_sem_consultas(self):

        usuarios = [
            criar_usuario_teste(
                consultas=0
            )
        ]

        self.assertEqual(
            pmu.gerar_ranking_usuarios(usuarios),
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

                    pmu.gerar_ranking_usuarios(
                        self.usuarios,
                        limite=limite,
                    )

    def test_ranking_nao_modifica_lista_original(self):

        original = list(self.usuarios)

        pmu.gerar_ranking_usuarios(
            self.usuarios
        )

        self.assertEqual(
            self.usuarios,
            original,
        )


class TestTabelaUsuarios(unittest.TestCase):

    def test_tabela_vazia(self):

        self.assertEqual(
            pmu.gerar_tabela_usuarios([]),
            [],
        )

    def test_tabela_usuario_ativo(self):

        tabela = pmu.gerar_tabela_usuarios(
            [criar_usuario_teste()]
        )

        self.assertEqual(
            tabela[0]["Situação"],
            "Ativo",
        )

    def test_tabela_usuario_inativo(self):

        tabela = pmu.gerar_tabela_usuarios(
            [
                criar_usuario_teste(
                    ativo=False
                )
            ]
        )

        self.assertEqual(
            tabela[0]["Situação"],
            "Inativo",
        )

    def test_tabela_formata_perfil(self):

        tabela = pmu.gerar_tabela_usuarios(
            [
                criar_usuario_teste(
                    perfil="gestor"
                )
            ]
        )

        self.assertEqual(
            tabela[0]["Perfil"],
            "Gestor",
        )

    def test_tabela_formata_taxa_respostas(self):

        tabela = pmu.gerar_tabela_usuarios(
            [
                criar_usuario_teste(
                    taxa_sucesso=80.25
                )
            ]
        )

        self.assertEqual(
            tabela[0][
                "Taxa de respostas completas"
            ],
            "80,25%",
        )

    def test_tabela_sem_consultas(self):

        tabela = pmu.gerar_tabela_usuarios(
            [
                criar_usuario_teste(
                    consultas=0
                )
            ]
        )

        self.assertEqual(
            tabela[0][
                "Taxa de respostas completas"
            ],
            "—",
        )

    def test_tabela_ultima_atividade(self):

        tabela = pmu.gerar_tabela_usuarios(
            [criar_usuario_teste()]
        )

        self.assertEqual(
            tabela[0]["Última atividade"],
            "27/11/2026 às 12:30",
        )

    def test_tabela_preserva_uso_desconhecido_ia(self):

        tabela = pmu.gerar_tabela_usuarios(
            [
                criar_usuario_teste(
                    consultas_com_ia=3,
                    consultas_sem_ia=2,
                    consultas_uso_ia_desconhecido=5,
                )
            ]
        )

        self.assertEqual(
            tabela[0]["Uso de IA desconhecido"],
            5,
        )

    def test_tabela_nao_exibe_identificadores_internos(self):

        tabela = pmu.gerar_tabela_usuarios(
            [criar_usuario_teste()]
        )

        self.assertNotIn(
            "usuario_id",
            tabela[0],
        )

        self.assertNotIn(
            "empresa_id",
            tabela[0],
        )


class TestRenderizacaoUsuarios(unittest.TestCase):

    def setUp(self):

        self.fabrica = MagicMock()

        self.empresa_id = "empresa-teste"

        self.periodo = pm.resolver_periodo(
            "todo_historico"
        )

        self.usuarios = [
            criar_usuario_teste()
        ]

    def preparar_streamlit(self, streamlit):

        streamlit.columns.side_effect = (

            lambda quantidade: tuple(

                MagicMock()

                for _ in range(quantidade)
            )
        )

    def test_renderiza_resumo(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit:

            self.preparar_streamlit(
                streamlit
            )

            pmu.renderizar_resumo_usuarios(
                self.usuarios
            )

            self.assertEqual(
                streamlit.columns.call_count,
                2,
            )

    def test_renderiza_ranking(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit:

            pmu.renderizar_ranking_usuarios(
                self.usuarios
            )

            streamlit.bar_chart.assert_called_once()

    def test_ranking_sem_usuarios(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit:

            pmu.renderizar_ranking_usuarios(
                []
            )

            streamlit.info.assert_called_once()

            streamlit.bar_chart.assert_not_called()

    def test_relatorio_sem_usuarios(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit:

            pmu.renderizar_detalhes_usuario(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                usuarios=[],
            )

            streamlit.selectbox.assert_not_called()

    def test_relatorio_sem_selecao(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "renderizar_consumo_individual",
        ) as consumo:

            streamlit.selectbox.return_value = None

            pmu.renderizar_detalhes_usuario(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                usuarios=self.usuarios,
            )

            consumo.assert_not_called()

    def test_relatorio_com_usuario_selecionado(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "renderizar_consumo_individual",
        ) as consumo:

            self.preparar_streamlit(
                streamlit
            )

            streamlit.selectbox.return_value = (
                "usuario-1"
            )

            pmu.renderizar_detalhes_usuario(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                usuarios=self.usuarios,
            )

            consumo.assert_called_once_with(
                self.fabrica,
                empresa_id=self.empresa_id,
                usuario_id="usuario-1",
                periodo=self.periodo,
            )

    def test_relatorio_rejeita_usuario_fora_das_opcoes(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "renderizar_consumo_individual",
        ) as consumo:

            streamlit.selectbox.return_value = (
                "outro-usuario"
            )

            pmu.renderizar_detalhes_usuario(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
                usuarios=self.usuarios,
            )

            consumo.assert_not_called()

    def test_consumo_sem_chamadas(self):

        dados = {
            "total_chamadas": 0,
            "chamadas_sucesso": 0,
            "chamadas_erro": 0,
            "tokens_entrada": 0,
            "tokens_saida": 0,
            "tokens_total": 0,
            "chamadas_com_total_tokens": 0,
        }

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_utilizacao_usuario",
            return_value=dados,
        ):

            self.preparar_streamlit(
                streamlit
            )

            pmu.renderizar_consumo_individual(
                self.fabrica,
                empresa_id=self.empresa_id,
                usuario_id="usuario-1",
                periodo=self.periodo,
            )

            streamlit.info.assert_called_once()

            streamlit.warning.assert_not_called()

    def test_consumo_com_metadados_incompletos(self):

        dados = {
            "total_chamadas": 10,
            "chamadas_sucesso": 8,
            "chamadas_erro": 2,
            "tokens_entrada": 1000,
            "tokens_saida": 500,
            "tokens_total": 1500,
            "chamadas_com_total_tokens": 8,
        }

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_utilizacao_usuario",
            return_value=dados,
        ):

            self.preparar_streamlit(
                streamlit
            )

            pmu.renderizar_consumo_individual(
                self.fabrica,
                empresa_id=self.empresa_id,
                usuario_id="usuario-1",
                periodo=self.periodo,
            )

            streamlit.warning.assert_called_once()

    def test_consumo_com_total_tokens_completo(self):

        dados = {
            "total_chamadas": 10,
            "chamadas_sucesso": 10,
            "chamadas_erro": 0,
            "tokens_entrada": 1000,
            "tokens_saida": 500,
            "tokens_total": 1500,
            "chamadas_com_total_tokens": 10,
        }

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_utilizacao_usuario",
            return_value=dados,
        ):

            self.preparar_streamlit(
                streamlit
            )

            pmu.renderizar_consumo_individual(
                self.fabrica,
                empresa_id=self.empresa_id,
                usuario_id="usuario-1",
                periodo=self.periodo,
            )

            streamlit.warning.assert_not_called()

            streamlit.error.assert_not_called()

    def test_consumo_trata_falha_sem_expor_dados(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_utilizacao_usuario",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ):

            pmu.renderizar_consumo_individual(
                self.fabrica,
                empresa_id=self.empresa_id,
                usuario_id="usuario-1",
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

    def test_painel_sem_usuarios(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_metricas_usuarios",
            return_value=[],
        ), patch.object(
            pmu,
            "renderizar_resumo_usuarios",
        ) as resumo, patch.object(
            pmu,
            "renderizar_filtros_usuarios",
        ) as filtros:

            pmu.renderizar_metricas_usuarios(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            resumo.assert_called_once_with([])

            filtros.assert_not_called()

            streamlit.info.assert_called_once()

    def test_painel_sem_resultados_nos_filtros(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_metricas_usuarios",
            return_value=self.usuarios,
        ), patch.object(
            pmu,
            "renderizar_resumo_usuarios",
        ), patch.object(
            pmu,
            "renderizar_filtros_usuarios",
            return_value=[],
        ):

            pmu.renderizar_metricas_usuarios(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            streamlit.info.assert_called_once()

            streamlit.dataframe.assert_not_called()

    def test_painel_completo(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_metricas_usuarios",
            return_value=self.usuarios,
        ), patch.object(
            pmu,
            "renderizar_resumo_usuarios",
        ), patch.object(
            pmu,
            "renderizar_filtros_usuarios",
            return_value=self.usuarios,
        ), patch.object(
            pmu,
            "renderizar_ranking_usuarios",
        ) as ranking, patch.object(
            pmu,
            "renderizar_detalhes_usuario",
        ) as detalhes:

            pmu.renderizar_metricas_usuarios(
                self.fabrica,
                empresa_id=self.empresa_id,
                periodo=self.periodo,
            )

            ranking.assert_called_once_with(
                self.usuarios
            )

            streamlit.dataframe.assert_called_once()

            detalhes.assert_called_once()

    def test_painel_trata_falha_carregamento(self):

        with patch.object(
            pmu,
            "st",
        ) as streamlit, patch.object(
            pmu,
            "carregar_metricas_usuarios",
            side_effect=RuntimeError(
                "Informacao interna sensivel"
            ),
        ):

            pmu.renderizar_metricas_usuarios(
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


class TestIntegracaoPainelUsuarios(unittest.TestCase):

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
            "Maria",
            "maria@empresa.com",
        )

        self.segundo_usuario_id = self.criar_usuario(
            self.empresa_id,
            "Joao",
            "joao@empresa.com",
            ativo=False,
        )

        self.outro_usuario_id = self.criar_usuario(
            self.outra_empresa_id,
            "Carlos",
            "carlos@outraempresa.com",
        )

        self.periodo = pm.resolver_periodo(
            "todo_historico"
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

    def registrar_chamada(
        self,
        empresa_id,
        usuario_id,
    ):

        chamada = mi.RegistroChamadaIA(
            modelo="modelo-teste",
            provedor="gemini",
            sucesso=True,
            duracao_ms=1500.0,
            consumo=mi.ConsumoTokens(
                tokens_entrada=1000,
                tokens_saida=200,
                tokens_total=1200,
            ),
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = pu.registrar_utilizacao_ia(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                chamada=chamada,
            )

            registro.criado_em_utc = datetime(
                2026, 11, 27, 15, 0,
                tzinfo=timezone.utc,
            )

    def carregar_usuarios(self):

        return pmu.carregar_metricas_usuarios(
            self.fabrica,
            empresa_id=self.empresa_id,
            periodo=self.periodo,
        )

    def carregar_consumo(self, usuario_id):

        return pmu.carregar_utilizacao_usuario(
            self.fabrica,
            empresa_id=self.empresa_id,
            usuario_id=usuario_id,
            periodo=self.periodo,
        )

    def test_carrega_usuarios_do_banco(self):

        usuarios = self.carregar_usuarios()

        self.assertEqual(
            len(usuarios),
            2,
        )

    def test_isolamento_entre_empresas(self):

        usuarios = self.carregar_usuarios()

        ids = {

            usuario["usuario_id"]

            for usuario in usuarios
        }

        self.assertNotIn(
            self.outro_usuario_id,
            ids,
        )

    def test_inclui_usuario_inativo(self):

        usuarios = self.carregar_usuarios()

        inativos = [

            usuario

            for usuario in usuarios

            if not usuario["ativo"]
        ]

        self.assertEqual(
            len(inativos),
            1,
        )

        self.assertEqual(
            inativos[0]["usuario_id"],
            self.segundo_usuario_id,
        )

    def test_inclui_usuarios_sem_consultas(self):

        usuarios = self.carregar_usuarios()

        self.assertTrue(
            all(
                usuario["total_consultas"] == 0
                for usuario in usuarios
            )
        )

    def test_contrato_real_indicadores(self):

        usuarios = self.carregar_usuarios()

        tabela = pmu.gerar_tabela_usuarios(
            usuarios
        )

        resumo = pmu.resumir_metricas_usuarios(
            usuarios
        )

        self.assertEqual(
            len(tabela),
            2,
        )

        self.assertEqual(
            resumo["usuarios_ativos"],
            1,
        )

        self.assertEqual(
            resumo["usuarios_inativos"],
            1,
        )

    def test_consumo_individual_sem_chamadas(self):

        dados = self.carregar_consumo(
            self.usuario_id
        )

        self.assertEqual(
            dados["total_chamadas"],
            0,
        )

    def test_consumo_individual_com_chamadas(self):

        self.registrar_chamada(
            self.empresa_id,
            self.usuario_id,
        )

        dados = self.carregar_consumo(
            self.usuario_id
        )

        self.assertEqual(
            dados["total_chamadas"],
            1,
        )

        self.assertEqual(
            dados["tokens_total"],
            1200,
        )

    def test_consumo_individual_isolado(self):

        self.registrar_chamada(
            self.empresa_id,
            self.usuario_id,
        )

        self.registrar_chamada(
            self.empresa_id,
            self.segundo_usuario_id,
        )

        self.registrar_chamada(
            self.outra_empresa_id,
            self.outro_usuario_id,
        )

        dados = self.carregar_consumo(
            self.usuario_id
        )

        self.assertEqual(
            dados["total_chamadas"],
            1,
        )

        self.assertEqual(
            dados["tokens_total"],
            1200,
        )

    def test_rejeita_consumo_de_outra_empresa(self):

        with self.assertRaises(ValueError):

            self.carregar_consumo(
                self.outro_usuario_id
            )

    def test_rejeita_usuario_inexistente(self):

        with self.assertRaises(ValueError):

            self.carregar_consumo(
                "usuario-inexistente"
            )

    def test_rejeita_empresa_inexistente(self):

        with self.assertRaises(ValueError):

            pmu.carregar_metricas_usuarios(
                self.fabrica,
                empresa_id="empresa-inexistente",
                periodo=self.periodo,
            )

    def test_consumo_respeita_periodo(self):

        self.registrar_chamada(
            self.empresa_id,
            self.usuario_id,
        )

        periodo = pm.resolver_periodo(
            "ontem",
            referencia=datetime(
                2026, 11, 27, 15, 0,
                tzinfo=timezone.utc,
            ),
        )

        dados = pmu.carregar_utilizacao_usuario(
            self.fabrica,
            empresa_id=self.empresa_id,
            usuario_id=self.usuario_id,
            periodo=periodo,
        )

        self.assertEqual(
            dados["total_chamadas"],
            0,
        )


if __name__ == "__main__":
    unittest.main()