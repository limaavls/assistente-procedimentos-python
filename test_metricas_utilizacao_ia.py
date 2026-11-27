import unittest

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import banco
import monitoramento_ia as mi
import metricas_utilizacao_ia as mu
import persistencia_utilizacao_ia as pu
import periodos_metricas as pm

from modelos import Empresa, Usuario


class TestMetricasUtilizacaoIA(unittest.TestCase):

    def setUp(self):

        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(self.engine)

        self.fabrica = banco.criar_fabrica_sessoes(
            self.engine
        )

        self.referencia = datetime(
            2026, 11, 26, 18, 0,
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
            modelo="gemini-modelo-teste",
            sucesso=True,
            duracao_ms=1500.0,
            consumo=mi.ConsumoTokens(
                tokens_entrada=1000,
                tokens_saida=200,
                tokens_total=1300,
                tokens_pensamento=100,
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
        }

        argumentos.update(alteracoes)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return mu.gerar_metricas_utilizacao_ia(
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

    def criar_chamada_erro(self):

        return mi.RegistroChamadaIA(
            modelo="gemini-modelo-teste",
            sucesso=False,
            duracao_ms=2000.0,
            consumo=mi.ConsumoTokens(),
            tipo_erro="ErroAPI",
            codigo_erro=429,
        )

    def criar_chamada_sem_metadados(self):

        return replace(
            self.chamada,
            consumo=mi.ConsumoTokens(),
        )

    def test_empresa_sem_registros(self):

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            0,
        )

        self.assertEqual(
            metricas.tokens_total,
            0,
        )

        self.assertEqual(
            metricas.chamadas_sucesso,
            0,
        )

        self.assertEqual(
            metricas.chamadas_erro,
            0,
        )

    def test_contabiliza_uma_chamada(self):

        self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.chamadas_sucesso,
            1,
        )

    def test_contabiliza_multiplas_chamadas(self):

        for _ in range(5):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            5,
        )

        self.assertEqual(
            metricas.chamadas_sucesso,
            5,
        )

    def test_contabiliza_chamadas_com_erro(self):

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.chamadas_erro,
            1,
        )

        self.assertEqual(
            metricas.chamadas_sucesso,
            0,
        )

    def test_soma_tokens_entrada(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_entrada,
            3000,
        )

    def test_soma_tokens_saida(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_saida,
            600,
        )

    def test_soma_tokens_total(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_total,
            3900,
        )

    def test_soma_tokens_pensamento(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_pensamento,
            300,
        )

    def test_soma_tokens_cache(self):

        chamada = replace(
            self.chamada,
            consumo=replace(
                self.chamada.consumo,
                tokens_cache=500,
            ),
        )

        self.registrar(chamada)
        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_cache,
            1000,
        )

    def test_preserva_total_informado_pelo_provedor(
        self,
    ):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=1000,
                tokens_saida=200,
                tokens_total=1500,
                tokens_pensamento=300,
                tokens_cache=500,
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_total,
            1500,
        )

    def test_chamadas_sem_metadados(self):

        self.registrar(
            self.criar_chamada_sem_metadados()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_sem_metadados,
            1,
        )

        self.assertEqual(
            metricas.chamadas_com_metadados,
            0,
        )

    def test_chamadas_com_metadados(self):

        self.registrar()
        self.registrar()

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_com_metadados,
            2,
        )

        self.assertEqual(
            metricas.chamadas_sem_metadados,
            0,
        )

    def test_metadados_parciais(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=500
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_entrada,
            500,
        )

        self.assertEqual(
            metricas.chamadas_com_metadados,
            1,
        )

        self.assertEqual(
            metricas.chamadas_com_total_tokens,
            0,
        )

    def test_zero_tokens_conta_como_metadado(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=0
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.chamadas_com_metadados,
            1,
        )

        self.assertEqual(
            metricas.chamadas_com_total_tokens,
            1,
        )

        self.assertEqual(
            metricas.media_tokens_por_chamada,
            0.0,
        )

    def test_total_ausente_nao_e_inventado(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=1000,
                tokens_saida=200,
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.tokens_total,
            0,
        )

        self.assertEqual(
            metricas.chamadas_com_total_tokens,
            0,
        )

        self.assertIsNone(
            metricas.media_tokens_por_chamada
        )

    def test_taxa_sucesso(self):

        self.registrar()
        self.registrar()
        self.registrar()
        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.taxa_sucesso,
            75.0,
        )

    def test_taxa_erros(self):

        self.registrar()
        self.registrar()
        self.registrar()
        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.taxa_erros,
            25.0,
        )

    def test_percentuais_sem_chamadas(self):

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.taxa_sucesso,
            0.0,
        )

        self.assertEqual(
            metricas.taxa_erros,
            0.0,
        )

        self.assertEqual(
            metricas.cobertura_metadados,
            0.0,
        )

    def test_cobertura_metadados(self):

        self.registrar()
        self.registrar()

        self.registrar(
            self.criar_chamada_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.cobertura_metadados,
            50.0,
        )

    def test_cobertura_total_tokens(self):

        self.registrar()

        chamada_parcial = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=500
            ),
        )

        self.registrar(chamada_parcial)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.cobertura_metadados,
            100.0,
        )

        self.assertEqual(
            metricas.cobertura_total_tokens,
            50.0,
        )

    def test_media_tokens_por_chamada(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=2700
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.media_tokens_por_chamada,
            2000.0,
        )

    def test_media_ignora_total_desconhecido(self):

        self.registrar()

        self.registrar(
            self.criar_chamada_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            3,
        )

        self.assertEqual(
            metricas.media_tokens_por_chamada,
            1300.0,
        )

    def test_media_sem_registros(self):

        metricas = self.obter_metricas()

        self.assertIsNone(
            metricas.media_tokens_por_chamada
        )

    def test_isolamento_entre_empresas(self):

        self.registrar()

        for _ in range(4):

            self.registrar(
                empresa_id=self.outra_empresa_id,
                usuario_id=self.outro_usuario_id,
            )

        empresa = self.obter_metricas()

        outra_empresa = self.obter_metricas(
            empresa_id=self.outra_empresa_id
        )

        self.assertEqual(
            empresa.total_chamadas,
            1,
        )

        self.assertEqual(
            empresa.tokens_total,
            1300,
        )

        self.assertEqual(
            outra_empresa.total_chamadas,
            4,
        )

        self.assertEqual(
            outra_empresa.tokens_total,
            5200,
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
            metricas.usuario_id,
            self.segundo_usuario_id,
        )

        self.assertEqual(
            metricas.total_chamadas,
            3,
        )

        self.assertEqual(
            metricas.tokens_total,
            3900,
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

    def test_registros_sem_usuario_entram_no_total(
        self,
    ):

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

    def test_rejeita_usuario_de_outra_empresa(self):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.obter_metricas(
                usuario_id=self.outro_usuario_id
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

    def test_periodo_hoje(self):

        self.registrar()

        self.registrar(
            data=self.referencia
            - timedelta(days=1)
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.tokens_total,
            1300,
        )

    def test_periodo_ultimos_7_dias(self):

        for dias in (0, 2, 6, 7, 30):

            self.registrar(
                data=self.referencia
                - timedelta(days=dias)
            )

        periodo = self.resolver_periodo(
            "ultimos_7_dias"
        )

        metricas = self.obter_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            3,
        )

        self.assertEqual(
            metricas.tokens_total,
            3900,
        )

    def test_limites_do_periodo(self):

        periodo = self.resolver_periodo(
            "hoje"
        )

        self.registrar(
            data=periodo.inicio_utc
            - timedelta(microseconds=1)
        )

        self.registrar(
            data=periodo.inicio_utc
        )

        self.registrar(
            data=periodo.fim_utc
            - timedelta(microseconds=1)
        )

        self.registrar(
            data=periodo.fim_utc
        )

        metricas = self.obter_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.tokens_total,
            2600,
        )

    def test_periodo_sem_chamadas(self):

        self.registrar(
            data=self.referencia
            - timedelta(days=60)
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo=periodo
        )

        self.assertEqual(
            metricas.total_chamadas,
            0,
        )

        self.assertIsNone(
            metricas.media_tokens_por_chamada
        )

    def test_combina_usuario_e_periodo(self):

        self.registrar()

        self.registrar(
            usuario_id=self.segundo_usuario_id
        )

        self.registrar(
            usuario_id=self.segundo_usuario_id,
            data=self.referencia
            - timedelta(days=30),
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            usuario_id=self.segundo_usuario_id,
            periodo=periodo,
        )

        self.assertEqual(
            metricas.total_chamadas,
            1,
        )

        self.assertEqual(
            metricas.tokens_total,
            1300,
        )

    def test_rejeita_periodo_invalido(self):

        from metricas_corporativas import (
            ErroMetricasCorporativas,
        )

        with self.assertRaises(
            ErroMetricasCorporativas
        ):

            self.obter_metricas(
                periodo="hoje"
            )

    def test_consolida_modelos_diferentes(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            modelo="gemini-outro-modelo",
            consumo=mi.ConsumoTokens(
                tokens_total=2700
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.tokens_total,
            4000,
        )

    def test_consolida_chamadas_com_e_sem_erro(self):

        self.registrar()
        self.registrar()

        self.registrar(
            self.criar_chamada_erro()
        )

        self.registrar(
            self.criar_chamada_sem_metadados()
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_chamadas,
            4,
        )

        self.assertEqual(
            metricas.chamadas_sucesso,
            3,
        )

        self.assertEqual(
            metricas.chamadas_erro,
            1,
        )

        self.assertEqual(
            metricas.tokens_total,
            2600,
        )

        self.assertEqual(
            metricas.chamadas_com_metadados,
            2,
        )

        self.assertEqual(
            metricas.chamadas_sem_metadados,
            2,
        )

        self.assertEqual(
            metricas.media_tokens_por_chamada,
            1300.0,
        )

    def test_dicionario_para_painel(self):

        self.registrar()

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo=periodo
        )

        dados = (
            mu.metricas_utilizacao_para_dicionario(
                metricas
            )
        )

        self.assertEqual(
            dados["empresa_id"],
            self.empresa_id,
        )

        self.assertEqual(
            dados["total_chamadas"],
            1,
        )

        self.assertEqual(
            dados["tokens_total"],
            1300,
        )

        self.assertEqual(
            dados["taxa_sucesso"],
            100.0,
        )

        self.assertEqual(
            dados["cobertura_metadados"],
            100.0,
        )

        self.assertEqual(
            dados["periodo"]["identificador"],
            "hoje",
        )


if __name__ == "__main__":
    unittest.main()