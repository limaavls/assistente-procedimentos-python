import unittest
import json

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, localcontext

import banco
import monitoramento_ia as mi
import metricas_custos_ia as mc
import tarifas_ia as ti
import persistencia_utilizacao_ia as pu
import periodos_metricas as pm

from metricas_corporativas import (
    ErroMetricasCorporativas,
)

from modelos import Empresa, Usuario


class TestMetricasCustosIA(unittest.TestCase):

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

        self.tarifa = ti.TarifaModeloIA(
            provedor="gemini",
            modelo="modelo-a",
            preco_entrada=Decimal("0.30"),
            preco_saida=Decimal("2.50"),
            preco_pensamento=Decimal("2.50"),
            preco_cache=Decimal("0.03"),
            vigencia_inicio=date(2026, 11, 1),
            data_verificacao=date(2026, 11, 27),
            fonte=ti.FONTE_OFICIAL_GEMINI,
        )

        self.chamada = mi.RegistroChamadaIA(
            provedor="gemini",
            modelo="modelo-a",
            sucesso=True,
            duracao_ms=1500.0,
            consumo=mi.ConsumoTokens(
                tokens_entrada=1000,
                tokens_saida=200,
                tokens_total=1300,
                tokens_pensamento=100,
                tokens_cache=500,
            ),
        )

        self.custo_unitario = Decimal(
            "0.000915"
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
        chamada=None,
        data=None,
        **alteracoes,
    ):

        argumentos = {
            "empresa_id": self.empresa_id,
            "usuario_id": self.usuario_id,
            "chamada": (
                self.chamada
                if chamada is None
                else chamada
            ),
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
            "tarifas": (self.tarifa,),
        }

        argumentos.update(alteracoes)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return mc.gerar_metricas_custos_ia(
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

    def criar_sem_metadados(self):

        return replace(
            self.chamada,
            consumo=mi.ConsumoTokens(),
        )

    def criar_chamada_erro(self):

        return mi.RegistroChamadaIA(
            provedor="gemini",
            modelo="modelo-a",
            sucesso=False,
            duracao_ms=2000.0,
            consumo=mi.ConsumoTokens(),
            tipo_erro="ErroAPI",
            codigo_erro=429,
        )

    def test_empresa_sem_chamadas(self):

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            0,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0"),
        )

        self.assertEqual(
            metricas.situacao,
            "sem_chamadas",
        )

        self.assertIsNone(
            metricas.custo_medio_por_chamada
        )

    def test_consolida_uma_chamada(self):

        self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

    def test_consolida_multiplas_chamadas(self):

        for _ in range(5):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            5,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0.004575"),
        )

    def test_consolida_custo_entrada(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.custo_entrada_usd,
            Decimal("0.000450"),
        )

    def test_consolida_custo_saida(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.custo_saida_usd,
            Decimal("0.001500"),
        )

    def test_consolida_custo_pensamento(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.custo_pensamento_usd,
            Decimal("0.000750"),
        )

    def test_consolida_custo_cache(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.custo_cache_usd,
            Decimal("0.000045"),
        )

    def test_componentes_coincidem_com_total(self):

        for _ in range(5):

            self.registrar()

        metricas = self.obter_metricas()

        soma = (
            metricas.custo_entrada_usd
            + metricas.custo_saida_usd
            + metricas.custo_pensamento_usd
            + metricas.custo_cache_usd
        )

        self.assertEqual(
            soma,
            metricas.custo_conhecido_usd,
        )

    def test_custo_completo(self):

        self.registrar()

        metricas = self.obter_metricas()

        self.assertTrue(
            metricas.custo_completo
        )

        self.assertEqual(
            metricas.situacao,
            "completo",
        )

        self.assertEqual(
            metricas.cobertura_financeira,
            100.0,
        )

    def test_chamada_sem_tarifa(self):

        chamada = replace(
            self.chamada,
            modelo="modelo-desconhecido",
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

        self.assertEqual(
            metricas.chamadas_custo_indeterminado,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_chamada_sem_metadados(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_com_tarifa,
            1,
        )

        self.assertEqual(
            metricas.chamadas_custo_indeterminado,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_custo_parcial(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.situacao,
            "parcial",
        )

        self.assertEqual(
            metricas.custo_conhecido_usd,
            self.custo_unitario,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_custo_totalmente_indeterminado(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.situacao,
            "indeterminado",
        )

        self.assertEqual(
            metricas.chamadas_custo_determinado,
            0,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_cobertura_financeira(self):

        for _ in range(3):

            self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.cobertura_financeira,
            75.0,
        )

    def test_cobertura_tarifas(self):

        self.registrar()
        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="sem-tarifa",
            )
        )

        self.registrar(
            replace(
                self.chamada,
                modelo="outro-modelo",
            )
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.cobertura_tarifas,
            50.0,
        )

    def test_custo_medio_por_chamada(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                consumo=mi.ConsumoTokens(
                    tokens_entrada=1000,
                    tokens_saida=200,
                    tokens_pensamento=100,
                    tokens_cache=0,
                ),
            )
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.custo_medio_por_chamada,
            Decimal("0.0009825"),
        )

    def test_media_ignora_custos_indeterminados(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.custo_medio_por_chamada,
            self.custo_unitario,
        )

    def test_media_sem_custos_determinados(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        self.assertIsNone(
            self.obter_metricas()
            .custo_medio_por_chamada
        )

    def test_chamada_com_erro_sem_metadados(self):

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_erro,
            1,
        )

        self.assertEqual(
            metricas.chamadas_custo_indeterminado,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_chamada_com_erro_e_tokens_conhecidos(self):

        chamada = replace(
            self.chamada,
            sucesso=False,
            tipo_erro="ErroAPI",
            codigo_erro=500,
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_erro,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

    def test_contabiliza_sucessos_e_erros(self):

        self.registrar()
        self.registrar()

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_sucesso,
            2,
        )

        self.assertEqual(
            metricas.chamadas_erro,
            1,
        )

        self.assertEqual(
            metricas.total_chamadas,
            3,
        )

    def test_dados_consumo_incompativeis(self):

        chamada = replace(
            self.chamada,
            consumo=replace(
                self.chamada.consumo,
                tokens_cache=2000,
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_dados_invalidos,
            1,
        )

        self.assertEqual(
            metricas.chamadas_custo_indeterminado,
            1,
        )

        self.assertIn(
            "dados_consumo_invalidos",
            dict(
                metricas.motivos_indeterminacao
            ),
        )

    def test_dados_invalidos_nao_interrompem_consolidacao(
        self,
    ):

        self.registrar()

        chamada = replace(
            self.chamada,
            consumo=replace(
                self.chamada.consumo,
                tokens_cache=2000,
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.chamadas_dados_invalidos,
            1,
        )

        self.assertEqual(
            metricas.custo_conhecido_usd,
            self.custo_unitario,
        )

    def test_consolida_motivos_indeterminacao(self):

        chamada = replace(
            self.chamada,
            modelo="sem-tarifa",
        )

        self.registrar(chamada)
        self.registrar(chamada)

        metricas = self.obter_metricas()

        motivos = dict(
            metricas.motivos_indeterminacao
        )

        self.assertEqual(
            motivos["tarifa_nao_encontrada"],
            2,
        )

    def test_componentes_parciais_nao_entram_no_subtotal(
        self,
    ):

        chamada = replace(
            self.chamada,
            consumo=replace(
                self.chamada.consumo,
                tokens_cache=None,
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.custo_conhecido_usd,
            Decimal("0"),
        )

        self.assertEqual(
            metricas.custo_saida_usd,
            Decimal("0"),
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_isolamento_entre_empresas(self):

        self.registrar()

        for _ in range(4):

            self.registrar(
                empresa_id=self.outra_empresa_id,
                usuario_id=self.outro_usuario_id,
            )

        empresa = self.obter_metricas()

        outra = self.obter_metricas(
            empresa_id=self.outra_empresa_id
        )

        self.assertEqual(
            empresa.custo_total_usd,
            self.custo_unitario,
        )

        self.assertEqual(
            outra.custo_total_usd,
            Decimal("0.003660"),
        )

    def test_filtro_por_usuario(self):

        self.registrar()

        for _ in range(3):

            self.registrar(
                usuario_id=self.segundo_usuario_id
            )

        metricas = self.obter_metricas(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            metricas.total_chamadas,
            3,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0.002745"),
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

    def test_registros_sem_usuario(self):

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

        outra_tarifa = replace(
            self.tarifa,
            modelo="modelo-b",
        )

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
            )
        )

        metricas = self.obter_metricas(
            modelo="modelo-b",
            tarifas=(
                self.tarifa,
                outra_tarifa,
            ),
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

    def test_filtro_por_provedor(self):

        outra_tarifa = replace(
            self.tarifa,
            provedor="outro-provedor",
        )

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                provedor="outro-provedor",
            )
        )

        metricas = self.obter_metricas(
            provedor="outro-provedor",
            tarifas=(
                self.tarifa,
                outra_tarifa,
            ),
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

    def test_periodo_hoje(self):

        self.registrar()

        self.registrar(
            data=self.referencia
            - timedelta(days=1)
        )

        metricas = self.obter_metricas(
            periodo=self.resolver_periodo("hoje")
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

    def test_periodo_padrao_todo_historico(self):

        self.registrar()

        self.registrar(
            data=self.referencia
            - timedelta(days=10)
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

        metricas = self.obter_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0.001830"),
        )

    def test_combina_todos_os_filtros(self):

        self.registrar()

        self.registrar(
            usuario_id=self.segundo_usuario_id
        )

        self.registrar(
            usuario_id=self.segundo_usuario_id,
            data=self.referencia
            - timedelta(days=10),
        )

        self.registrar(
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        metricas = self.obter_metricas(
            usuario_id=self.segundo_usuario_id,
            provedor="gemini",
            modelo="modelo-a",
            periodo=self.resolver_periodo("hoje"),
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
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

    def test_utiliza_tarifa_historica(self):

        antiga = replace(
            self.tarifa,
            preco_entrada=Decimal("0.20"),
            vigencia_inicio=date(2026, 10, 1),
            vigencia_fim=date(2026, 11, 1),
        )

        self.registrar(
            data=datetime(
                2026, 10, 15, 12, 0,
                tzinfo=timezone.utc,
            )
        )

        self.registrar()

        metricas = self.obter_metricas(
            tarifas=(
                antiga,
                self.tarifa,
            )
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0.001780"),
        )

    def test_tarifa_nao_e_aplicada_retroativamente(self):

        self.registrar(
            data=datetime(
                2026, 10, 15, 12, 0,
                tzinfo=timezone.utc,
            )
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_simulacao_com_tarifa_atual(self):

        self.registrar(
            data=datetime(
                2026, 10, 15, 12, 0,
                tzinfo=timezone.utc,
            )
        )

        metricas = self.obter_metricas(
            data_referencia_tarifas=date(
                2026, 11, 27
            )
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
        )

        dados = (
            mc.metricas_custos_para_dicionario(
                metricas
            )
        )

        self.assertTrue(
            dados["simulacao_tarifaria"]
        )

    def test_rejeita_data_simulacao_invalida(self):

        with self.assertRaises(
            ti.ErroTarifasIA
        ):

            self.obter_metricas(
                data_referencia_tarifas="2026-11-27"
            )

    def test_rejeita_catalogo_sobreposto(self):

        outra = replace(
            self.tarifa,
            vigencia_inicio=date(
                2026, 11, 15
            ),
        )

        with self.assertRaises(
            ti.ErroTarifasIA
        ):

            self.obter_metricas(
                tarifas=(
                    self.tarifa,
                    outra,
                )
            )

    def test_catalogo_vazio(self):

        self.registrar()

        metricas = self.obter_metricas(
            tarifas=()
        )

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_consolida_modelos_com_tarifas_distintas(self):

        outra_tarifa = replace(
            self.tarifa,
            modelo="modelo-b",
            preco_entrada=Decimal("0.60"),
            preco_saida=Decimal("5.00"),
            preco_pensamento=Decimal("5.00"),
            preco_cache=Decimal("0.06"),
        )

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
            )
        )

        metricas = self.obter_metricas(
            tarifas=(
                self.tarifa,
                outra_tarifa,
            )
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0.002745"),
        )

    def test_custo_zero_com_tarifa_gratuita(self):

        gratuita = replace(
            self.tarifa,
            preco_entrada=Decimal("0"),
            preco_saida=Decimal("0"),
            preco_pensamento=Decimal("0"),
            preco_cache=Decimal("0"),
            plano="gratuito",
        )

        self.registrar()

        metricas = self.obter_metricas(
            plano="gratuito",
            tarifas=(gratuita,),
        )

        self.assertTrue(
            metricas.custo_completo
        )

        self.assertEqual(
            metricas.custo_total_usd,
            Decimal("0"),
        )

    def test_modalidade_sem_tarifa(self):

        self.registrar()

        metricas = self.obter_metricas(
            modalidade="batch"
        )

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

    def test_plano_sem_tarifa(self):

        self.registrar()

        metricas = self.obter_metricas(
            plano="gratuito"
        )

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

    def test_normaliza_modalidade_e_plano(self):

        self.registrar()

        metricas = self.obter_metricas(
            modalidade=" STANDARD ",
            plano=" PAGO ",
        )

        self.assertEqual(
            metricas.modalidade,
            "standard",
        )

        self.assertEqual(
            metricas.plano,
            "pago",
        )

        self.assertEqual(
            metricas.custo_total_usd,
            self.custo_unitario,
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
            metricas.custo_total_usd,
            self.custo_unitario * quantidade,
        )

    def test_soma_preserva_precisao_decimal(self):

        primeiro = Decimal(
            "1000000000000000000000000000000"
        )

        segundo = Decimal(
            "0.00000000000000000001"
        )

        with localcontext() as contexto:

            contexto.prec = 80

            esperado = primeiro + segundo

        self.assertEqual(
            mc.somar_valores_monetarios(
                primeiro,
                segundo,
            ),
            esperado,
        )

    def test_divisao_sem_quantidade(self):

        self.assertIsNone(
            mc.dividir_valor_monetario(
                Decimal("10"),
                0,
            )
        )

    def test_divisao_decimal(self):

        self.assertEqual(
            mc.dividir_valor_monetario(
                Decimal("0.003"),
                3,
            ),
            Decimal("0.001"),
        )

    def test_data_utc_sem_timezone(self):

        data = datetime(
            2026, 11, 27, 13, 0
        )

        self.assertEqual(
            mc.obter_data_registro_utc(data),
            date(2026, 11, 27),
        )

    def test_data_utc_com_mudanca_de_dia(self):

        data = datetime(
            2026, 11, 26, 23, 0,
            tzinfo=timezone(
                timedelta(hours=-3)
            ),
        )

        self.assertEqual(
            mc.obter_data_registro_utc(data),
            date(2026, 11, 27),
        )

    def test_rejeita_data_registro_invalida(self):

        with self.assertRaises(
            mc.ErroMetricasCustosIA
        ):

            mc.obter_data_registro_utc(
                "2026-11-27"
            )

    def test_primeira_consulta_real_sem_tarifa_historica(
        self,
    ):

        chamada = replace(
            self.chamada,
            modelo="gemini-3.5-flash-lite",
            consumo=mi.ConsumoTokens(
                tokens_entrada=779,
                tokens_saida=109,
                tokens_total=888,
            ),
        )

        self.registrar(
            chamada,
            data=datetime(
                2026, 11, 26, 23, 49,
                tzinfo=timezone.utc,
            ),
        )

        metricas = self.obter_metricas(
            tarifas=ti.TARIFAS_PADRAO
        )

        self.assertEqual(
            metricas.chamadas_sem_tarifa,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_simulacao_real_com_metadados_incompletos(
        self,
    ):

        chamada = replace(
            self.chamada,
            modelo="gemini-3.5-flash-lite",
            consumo=mi.ConsumoTokens(
                tokens_entrada=779,
                tokens_saida=109,
                tokens_total=888,
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas(
            tarifas=ti.TARIFAS_PADRAO,
            data_referencia_tarifas=date(
                2026, 11, 27
            ),
        )

        self.assertEqual(
            metricas.chamadas_com_tarifa,
            1,
        )

        self.assertIsNone(
            metricas.custo_total_usd
        )

    def test_dicionario_para_painel(self):

        self.registrar()

        metricas = self.obter_metricas()

        dados = (
            mc.metricas_custos_para_dicionario(
                metricas
            )
        )

        self.assertEqual(
            dados["moeda"],
            "USD",
        )

        self.assertEqual(
            dados["total_chamadas"],
            1,
        )

        self.assertEqual(
            Decimal(dados["custo_total_usd"]),
            self.custo_unitario,
        )

        self.assertEqual(
            dados["situacao"],
            "completo",
        )

        self.assertFalse(
            dados["simulacao_tarifaria"]
        )

    def test_dicionario_preserva_custo_desconhecido(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        dados = (
            mc.metricas_custos_para_dicionario(
                self.obter_metricas()
            )
        )

        self.assertIsNone(
            dados["custo_total_usd"]
        )

        self.assertEqual(
            dados["situacao"],
            "indeterminado",
        )

    def test_serializacao_json_preserva_precisao(self):

        self.registrar()

        metricas = self.obter_metricas()

        dados = (
            mc.metricas_custos_para_dicionario(
                metricas
            )
        )

        recuperado = json.loads(
            json.dumps(dados)
        )

        self.assertEqual(
            Decimal(
                recuperado["custo_total_usd"]
            ),
            metricas.custo_total_usd,
        )

    def test_consistencia_custos_por_usuario(self):

        self.registrar()

        for _ in range(3):

            self.registrar(
                usuario_id=self.segundo_usuario_id
            )

        empresa = self.obter_metricas()

        primeiro = self.obter_metricas(
            usuario_id=self.usuario_id
        )

        segundo = self.obter_metricas(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            empresa.custo_total_usd,
            primeiro.custo_total_usd
            + segundo.custo_total_usd,
        )


if __name__ == "__main__":
    unittest.main()