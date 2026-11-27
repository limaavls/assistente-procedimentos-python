import unittest
import json

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import banco
import monitoramento_ia as mi
import metricas_desempenho_ia as md
import persistencia_utilizacao_ia as pu
import periodos_metricas as pm
import metricas_utilizacao_ia as mu

from metricas_corporativas import (
    ErroMetricasCorporativas,
)

from modelos import Empresa, Usuario


class TestMetricasDesempenhoIA(unittest.TestCase):

    def setUp(self):

        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(self.engine)

        self.fabrica = banco.criar_fabrica_sessoes(
            self.engine
        )

        self.referencia = datetime(
            2026, 11, 27, 13, 0,
            tzinfo=timezone.utc,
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

        self.segundo_usuario_id = self.criar_usuario(
            self.empresa_id,
            "joao@empresa.com",
        )

        self.outro_usuario_id = self.criar_usuario(
            self.outra_empresa_id,
            "carlos@outraempresa.com",
        )

        self.chamada = mi.RegistroChamadaIA(
            provedor="gemini",
            modelo="modelo-a",
            sucesso=True,
            duracao_ms=1500.0,
            consumo=mi.ConsumoTokens(
                tokens_entrada=1000,
                tokens_saida=200,
                tokens_total=1200,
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
                nome="Usuário Teste",
                email=email,
                perfil="colaborador",
            )

            sessao.add(usuario)
            sessao.flush()

            return usuario.id

    def registrar(
        self,
        duracao=1500.0,
        chamada=None,
        data=None,
        **alteracoes,
    ):

        if chamada is None:

            chamada = replace(
                self.chamada,
                duracao_ms=duracao,
            )

        argumentos = {
            "empresa_id": self.empresa_id,
            "usuario_id": self.usuario_id,
            "chamada": chamada,
        }

        argumentos.update(alteracoes)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = pu.registrar_utilizacao_ia(
                sessao,
                **argumentos,
            )

            registro.criado_em_utc = (
                self.referencia
                if data is None
                else data
            )

            sessao.flush()

            return registro.id

    def obter_metricas(self, **alteracoes):

        argumentos = {
            "empresa_id": self.empresa_id,
        }

        argumentos.update(alteracoes)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return md.gerar_metricas_desempenho_ia(
                sessao,
                **argumentos,
            )

    def resolver_periodo(
        self,
        identificador,
        **kwargs,
    ):

        return pm.resolver_periodo(
            identificador,
            referencia=self.referencia,
            **kwargs,
        )

    def criar_chamada_erro(
        self,
        duracao=2000.0,
    ):

        return mi.RegistroChamadaIA(
            provedor="gemini",
            modelo="modelo-a",
            sucesso=False,
            duracao_ms=duracao,
            consumo=mi.ConsumoTokens(),
            tipo_erro="ErroAPI",
            codigo_erro=429,
        )

    def test_valida_duracao_inteira(self):

        self.assertEqual(
            md.validar_duracao_desempenho(1500),
            1500.0,
        )

    def test_valida_duracao_decimal(self):

        self.assertEqual(
            md.validar_duracao_desempenho(
                1500.123
            ),
            1500.123,
        )

    def test_permite_duracao_zero(self):

        self.assertEqual(
            md.validar_duracao_desempenho(0),
            0.0,
        )

    def test_rejeita_duracoes_invalidas(self):

        valores = (
            -1,
            True,
            False,
            None,
            "1500",
            [],
            float("inf"),
            float("-inf"),
            float("nan"),
            10 ** 1000,
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(
                    md.ErroMetricasDesempenhoIA
                ):

                    md.validar_duracao_desempenho(
                        valor
                    )

    def test_valida_meta_desempenho(self):

        self.assertEqual(
            md.validar_meta_desempenho(5000),
            5000.0,
        )

    def test_rejeita_meta_zero(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            md.validar_meta_desempenho(0)

    def test_rejeita_metas_invalidas(self):

        valores = (
            -100,
            None,
            True,
            "5000",
            float("inf"),
            float("nan"),
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(
                    md.ErroMetricasDesempenhoIA
                ):

                    md.validar_meta_desempenho(
                        valor
                    )

    def test_calcula_media(self):

        self.assertEqual(
            md.calcular_media_duracoes(
                [1000, 2000, 3000]
            ),
            2000.0,
        )

    def test_media_sem_duracoes(self):

        self.assertIsNone(
            md.calcular_media_duracoes([])
        )

    def test_media_considera_zero(self):

        self.assertEqual(
            md.calcular_media_duracoes(
                [0, 1000]
            ),
            500.0,
        )

    def test_media_arredondada(self):

        self.assertEqual(
            md.calcular_media_duracoes(
                [1000.1234, 1000.5678]
            ),
            1000.346,
        )

    def test_media_rejeita_duracao_invalida(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            md.calcular_media_duracoes(
                [1000, -1]
            )

    def test_percentil_p50(self):

        self.assertEqual(
            md.calcular_percentil(
                [1000, 2000, 3000, 4000, 5000],
                50,
            ),
            3000.0,
        )

    def test_percentil_p50_quantidade_par(self):

        self.assertEqual(
            md.calcular_percentil(
                [1000, 2000, 3000, 4000],
                50,
            ),
            2000.0,
        )

    def test_percentil_p90(self):

        self.assertEqual(
            md.calcular_percentil(
                range(1, 101),
                90,
            ),
            90.0,
        )

    def test_percentil_p95(self):

        self.assertEqual(
            md.calcular_percentil(
                range(1, 101),
                95,
            ),
            95.0,
        )

    def test_percentil_p99(self):

        self.assertEqual(
            md.calcular_percentil(
                range(1, 101),
                99,
            ),
            99.0,
        )

    def test_percentil_zero_retorna_minimo(self):

        self.assertEqual(
            md.calcular_percentil(
                [3000, 1000, 2000],
                0,
            ),
            1000.0,
        )

    def test_percentil_cem_retorna_maximo(self):

        self.assertEqual(
            md.calcular_percentil(
                [3000, 1000, 2000],
                100,
            ),
            3000.0,
        )

    def test_percentil_ordena_valores(self):

        self.assertEqual(
            md.calcular_percentil(
                [5000, 1000, 3000, 2000, 4000],
                50,
            ),
            3000.0,
        )

    def test_percentil_com_um_valor(self):

        for percentil in (
            0,
            50,
            90,
            95,
            99,
            100,
        ):

            with self.subTest(percentil=percentil):

                self.assertEqual(
                    md.calcular_percentil(
                        [2597.827],
                        percentil,
                    ),
                    2597.827,
                )

    def test_percentil_sem_dados(self):

        self.assertIsNone(
            md.calcular_percentil([], 95)
        )

    def test_rejeita_percentis_invalidos(self):

        valores = (
            -1,
            101,
            None,
            True,
            "95",
            float("nan"),
            float("inf"),
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(
                    md.ErroMetricasDesempenhoIA
                ):

                    md.calcular_percentil(
                        [1000, 2000],
                        valor,
                    )

    def test_percentil_rejeita_duracao_invalida(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            md.calcular_percentil(
                [1000, -1],
                95,
            )

    def test_converte_milissegundos_para_segundos(self):

        self.assertEqual(
            md.milissegundos_para_segundos(
                2597.827
            ),
            2.598,
        )

    def test_conversao_segundos_preserva_none(self):

        self.assertIsNone(
            md.milissegundos_para_segundos(None)
        )

    def test_empresa_sem_chamadas(self):

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            0,
        )

        self.assertIsNone(
            metricas.duracao_media_ms
        )

        self.assertIsNone(
            metricas.p95_ms
        )

        self.assertEqual(
            metricas.situacao,
            "sem_chamadas",
        )

    def test_consolida_uma_chamada(self):

        self.registrar(1500)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            1500.0,
        )

        self.assertEqual(
            metricas.duracao_minima_ms,
            1500.0,
        )

        self.assertEqual(
            metricas.duracao_maxima_ms,
            1500.0,
        )

    def test_consolida_multiplas_chamadas(self):

        for duracao in (
            1000,
            2000,
            3000,
            4000,
            5000,
        ):

            self.registrar(duracao)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            5,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            3000.0,
        )

        self.assertEqual(
            metricas.p50_ms,
            3000.0,
        )

    def test_duracao_minima_e_maxima(self):

        for duracao in (
            5000,
            1000,
            9000,
            2000,
        ):

            self.registrar(duracao)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.duracao_minima_ms,
            1000.0,
        )

        self.assertEqual(
            metricas.duracao_maxima_ms,
            9000.0,
        )

    def test_percentis_consolidados(self):

        for duracao in range(1, 101):

            self.registrar(duracao)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.p50_ms,
            50.0,
        )

        self.assertEqual(
            metricas.p90_ms,
            90.0,
        )

        self.assertEqual(
            metricas.p95_ms,
            95.0,
        )

        self.assertEqual(
            metricas.p99_ms,
            99.0,
        )

    def test_meta_padrao(self):

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.meta_ms,
            5000.0,
        )

    def test_chamadas_dentro_da_meta(self):

        self.registrar(1000)
        self.registrar(2000)
        self.registrar(4000)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_dentro_meta,
            3,
        )

        self.assertEqual(
            metricas.percentual_dentro_meta,
            100.0,
        )

    def test_chamada_exatamente_na_meta(self):

        self.registrar(5000)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_dentro_meta,
            1,
        )

        self.assertEqual(
            metricas.chamadas_acima_meta,
            0,
        )

    def test_chamadas_acima_da_meta(self):

        self.registrar(6000)
        self.registrar(7000)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_acima_meta,
            2,
        )

        self.assertEqual(
            metricas.percentual_acima_meta,
            100.0,
        )

    def test_percentuais_da_meta(self):

        for duracao in (
            1000,
            2000,
            3000,
            7000,
        ):

            self.registrar(duracao)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.percentual_dentro_meta,
            75.0,
        )

        self.assertEqual(
            metricas.percentual_acima_meta,
            25.0,
        )

    def test_meta_personalizada(self):

        self.registrar(1500)
        self.registrar(2500)

        metricas = self.obter_metricas(
            meta_ms=2000
        )

        self.assertEqual(
            metricas.meta_ms,
            2000.0,
        )

        self.assertEqual(
            metricas.percentual_dentro_meta,
            50.0,
        )

    def test_rejeita_meta_personalizada_invalida(self):

        with self.assertRaises(
            md.ErroMetricasDesempenhoIA
        ):

            self.obter_metricas(
                meta_ms=-1000
            )

    def test_contabiliza_sucessos_e_erros(self):

        self.registrar(1000)
        self.registrar(2000)

        self.registrar(
            chamada=self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            3,
        )

        self.assertEqual(
            metricas.chamadas_sucesso,
            2,
        )

        self.assertEqual(
            metricas.chamadas_erro,
            1,
        )

    def test_media_apenas_sucessos(self):

        self.registrar(1000)
        self.registrar(3000)

        self.registrar(
            chamada=self.criar_chamada_erro(
                9000
            )
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.duracao_media_sucesso_ms,
            2000.0,
        )

    def test_media_apenas_erros(self):

        self.registrar(1000)

        self.registrar(
            chamada=self.criar_chamada_erro(
                4000
            )
        )

        self.registrar(
            chamada=self.criar_chamada_erro(
                6000
            )
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.duracao_media_erro_ms,
            5000.0,
        )

    def test_media_geral_inclui_erros(self):

        self.registrar(1000)

        self.registrar(
            chamada=self.criar_chamada_erro(
                5000
            )
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.duracao_media_ms,
            3000.0,
        )

    def test_media_sem_chamadas_com_erro(self):

        self.registrar(1000)

        metricas = self.obter_metricas()

        self.assertIsNone(
            metricas.duracao_media_erro_ms
        )

    def test_media_sem_chamadas_bem_sucedidas(self):

        self.registrar(
            chamada=self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertIsNone(
            metricas.duracao_media_sucesso_ms
        )

    def test_taxas_sucesso_e_erro(self):

        for _ in range(3):

            self.registrar()

        self.registrar(
            chamada=self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.taxa_sucesso,
            75.0,
        )

        self.assertEqual(
            metricas.taxa_erros,
            25.0,
        )

    def test_cobertura_duracao_completa(self):

        self.registrar()
        self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_duracao_valida,
            2,
        )

        self.assertEqual(
            metricas.chamadas_duracao_invalida,
            0,
        )

        self.assertEqual(
            metricas.cobertura_duracao,
            100.0,
        )

        self.assertEqual(
            metricas.situacao,
            "disponivel",
        )

    def test_duracoes_invalidas_sao_excluidas(self):

        from unittest.mock import patch

        sessao = MagicMock()

        empresa = MagicMock()
        empresa.id = self.empresa_id

        resultado = MagicMock()

        resultado.__iter__.return_value = iter([
            (True, 1000.0),
            (True, float("inf")),
            (False, -100.0),
            (False, 3000.0),
        ])

        sessao.execute.return_value = resultado

        with patch.object(
            md,
            "validar_empresa",
            return_value=empresa,
        ), patch.object(
            md,
            "validar_usuario",
            return_value=None,
        ):

            metricas = (
                md.gerar_metricas_desempenho_ia(
                    sessao,
                    empresa_id=self.empresa_id,
                )
            )

        self.assertEqual(
            metricas.total_chamadas,
            4,
        )

        self.assertEqual(
            metricas.chamadas_duracao_valida,
            2,
        )

        self.assertEqual(
            metricas.chamadas_duracao_invalida,
            2,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            2000.0,
        )

        self.assertEqual(
            metricas.cobertura_duracao,
            50.0,
        )

        self.assertEqual(
            metricas.situacao,
            "parcial",
        )

        resultado.close.assert_called_once()

    def test_situacao_sem_duracoes_validas(self):

        metricas = md.MetricasDesempenhoIA(
            empresa_id=self.empresa_id,
            total_chamadas=2,
            chamadas_duracao_invalida=2,
        )

        self.assertEqual(
            metricas.situacao,
            "indisponivel",
        )

        self.assertEqual(
            metricas.cobertura_duracao,
            0.0,
        )

    def test_isolamento_entre_empresas(self):

        self.registrar(1000)

        self.registrar(
            9000,
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        empresa = self.obter_metricas()

        outra = self.obter_metricas(
            empresa_id=self.outra_empresa_id
        )

        self.assertEqual(
            empresa.duracao_media_ms,
            1000.0,
        )

        self.assertEqual(
            outra.duracao_media_ms,
            9000.0,
        )

    def test_filtro_por_usuario(self):

        self.registrar(1000)

        self.registrar(
            5000,
            usuario_id=self.segundo_usuario_id,
        )

        metricas = self.obter_metricas(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            5000.0,
        )

    def test_usuario_sem_chamadas(self):

        self.registrar()

        metricas = self.obter_metricas(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            metricas.total_chamadas,
            0,
        )

    def test_registro_sem_usuario(self):

        self.registrar()

        self.registrar(
            usuario_id=None
        )

        empresa = self.obter_metricas()

        usuario = self.obter_metricas(
            usuario_id=self.usuario_id
        )

        self.assertEqual(
            empresa.total_chamadas,
            2,
        )

        self.assertEqual(
            usuario.total_chamadas,
            1,
        )

    def test_rejeita_usuario_de_outra_empresa(self):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.obter_metricas(
                usuario_id=self.outro_usuario_id
            )

    def test_rejeita_empresa_inexistente(self):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.obter_metricas(
                empresa_id="empresa-inexistente"
            )

    def test_rejeita_usuario_inexistente(self):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.obter_metricas(
                usuario_id="usuario-inexistente"
            )

    def test_filtro_por_modelo(self):

        self.registrar(1000)

        chamada = replace(
            self.chamada,
            modelo="modelo-b",
            duracao_ms=5000,
        )

        self.registrar(chamada=chamada)

        metricas = self.obter_metricas(
            modelo="modelo-b"
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            5000.0,
        )

    def test_filtro_por_provedor(self):

        self.registrar(1000)

        chamada = replace(
            self.chamada,
            provedor="outro-provedor",
            duracao_ms=7000,
        )

        self.registrar(chamada=chamada)

        metricas = self.obter_metricas(
            provedor="outro-provedor"
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            7000.0,
        )

    def test_periodo_hoje(self):

        self.registrar(1000)

        self.registrar(
            9000,
            data=self.referencia
            - timedelta(days=1),
        )

        metricas = self.obter_metricas(
            periodo=self.resolver_periodo("hoje")
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            1000.0,
        )

    def test_periodo_padrao_todo_historico(self):

        self.registrar()

        self.registrar(
            data=self.referencia
            - timedelta(days=120)
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.periodo.identificador,
            "todo_historico",
        )

    def test_limites_do_periodo(self):

        periodo = self.resolver_periodo(
            "hoje"
        )

        self.registrar(
            9000,
            data=periodo.inicio_utc
            - timedelta(microseconds=1),
        )

        self.registrar(
            1000,
            data=periodo.inicio_utc,
        )

        self.registrar(
            3000,
            data=periodo.fim_utc
            - timedelta(microseconds=1),
        )

        self.registrar(
            9000,
            data=periodo.fim_utc,
        )

        metricas = self.obter_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            2000.0,
        )

    def test_combina_todos_os_filtros(self):

        self.registrar(1000)

        chamada = replace(
            self.chamada,
            modelo="modelo-b",
            duracao_ms=2500,
        )

        self.registrar(
            chamada=chamada,
            usuario_id=self.segundo_usuario_id,
        )

        self.registrar(
            chamada=chamada,
            usuario_id=self.segundo_usuario_id,
            data=self.referencia
            - timedelta(days=30),
        )

        self.registrar(
            chamada=chamada,
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        metricas = self.obter_metricas(
            usuario_id=self.segundo_usuario_id,
            provedor="gemini",
            modelo="modelo-b",
            periodo=self.resolver_periodo("hoje"),
            meta_ms=3000,
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            2500.0,
        )

        self.assertEqual(
            metricas.percentual_dentro_meta,
            100.0,
        )

    def test_rejeita_periodo_invalido(self):

        with self.assertRaises(
            ErroMetricasCorporativas
        ):

            self.obter_metricas(
                periodo="hoje"
            )

    def test_rejeita_filtros_textuais_invalidos(self):

        filtros = (
            {"provedor": ""},
            {"modelo": ""},
            {"provedor": 123},
            {"modelo": "a" * 161},
        )

        for filtro in filtros:

            with self.subTest(filtro=filtro):

                with self.assertRaises(
                    pu.ErroPersistenciaUtilizacaoIA
                ):

                    self.obter_metricas(
                        **filtro
                    )

    def test_processa_mais_de_mil_registros(self):

        quantidade = 1205

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            for _ in range(quantidade):

                registro = pu.registrar_utilizacao_ia(
                    sessao,
                    empresa_id=self.empresa_id,
                    usuario_id=self.usuario_id,
                    chamada=self.chamada,
                )

                registro.criado_em_utc = (
                    self.referencia
                )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            quantidade,
        )

        self.assertEqual(
            metricas.duracao_media_ms,
            1500.0,
        )

        self.assertEqual(
            metricas.p95_ms,
            1500.0,
        )

    def test_reproduz_primeira_consulta_real(self):

        chamada = replace(
            self.chamada,
            modelo="gemini-3.5-flash-lite",
            duracao_ms=2597.827,
        )

        self.registrar(chamada=chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.duracao_media_ms,
            2597.827,
        )

        self.assertEqual(
            metricas.duracao_media_segundos,
            2.598,
        )

        self.assertEqual(
            metricas.p95_segundos,
            2.598,
        )

        self.assertEqual(
            metricas.percentual_dentro_meta,
            100.0,
        )

    def test_dicionario_para_painel(self):

        self.registrar(2500)

        metricas = self.obter_metricas(
            periodo=self.resolver_periodo("hoje")
        )

        dados = (
            md.metricas_desempenho_para_dicionario(
                metricas
            )
        )

        self.assertEqual(
            dados["empresa_id"],
            self.empresa_id,
        )

        self.assertEqual(
            dados["duracao_media_segundos"],
            2.5,
        )

        self.assertEqual(
            dados["meta_segundos"],
            5.0,
        )

        self.assertEqual(
            dados["periodo"]["identificador"],
            "hoje",
        )

    def test_serializacao_json(self):

        self.registrar()

        metricas = self.obter_metricas()

        dados = (
            md.metricas_desempenho_para_dicionario(
                metricas
            )
        )

        recuperado = json.loads(
            json.dumps(dados)
        )

        self.assertEqual(
            recuperado,
            dados,
        )

    def test_consistencia_com_metricas_utilizacao(self):

        self.registrar()
        self.registrar()

        self.registrar(
            chamada=self.criar_chamada_erro()
        )

        desempenho = self.obter_metricas()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            utilizacao = (
                mu.gerar_metricas_utilizacao_ia(
                    sessao,
                    empresa_id=self.empresa_id,
                )
            )

        self.assertEqual(
            desempenho.total_chamadas,
            utilizacao.total_chamadas,
        )

        self.assertEqual(
            desempenho.chamadas_sucesso,
            utilizacao.chamadas_sucesso,
        )

        self.assertEqual(
            desempenho.chamadas_erro,
            utilizacao.chamadas_erro,
        )


if __name__ == "__main__":
    unittest.main()