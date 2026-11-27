import unittest

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import banco
import monitoramento_ia as mi
import metricas_modelos_ia as mm
import metricas_utilizacao_ia as mu
import persistencia_utilizacao_ia as pu
import periodos_metricas as pm

from metricas_corporativas import (
    ErroMetricasCorporativas,
)

from modelos import Empresa, Usuario


class TestMetricasModelosIA(unittest.TestCase):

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

            return mm.gerar_metricas_modelos_ia(
                sessao,
                **argumentos,
            )

    def obter_metricas_empresa(
        self,
        **alteracoes,
    ):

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

    def criar_chamada_erro(
        self,
        modelo="modelo-a",
    ):

        return mi.RegistroChamadaIA(
            provedor="gemini",
            modelo=modelo,
            sucesso=False,
            duracao_ms=2000.0,
            consumo=mi.ConsumoTokens(),
            tipo_erro="ErroAPI",
            codigo_erro=429,
        )

    def criar_outro_modelo(self):

        return replace(
            self.chamada,
            modelo="modelo-b",
        )

    def criar_sem_metadados(self):

        return replace(
            self.chamada,
            consumo=mi.ConsumoTokens(),
        )

    def test_empresa_sem_registros(self):

        self.assertEqual(
            self.obter_metricas(),
            (),
        )

    def test_identifica_provedor_e_modelo(self):

        self.registrar()

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.provedor,
            "gemini",
        )

        self.assertEqual(
            metricas.modelo,
            "modelo-a",
        )

        self.assertEqual(
            metricas.empresa_id,
            self.empresa_id,
        )

    def test_agrupa_chamadas_do_mesmo_modelo(self):

        for _ in range(5):

            self.registrar()

        resultado = self.obter_metricas()

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].total_chamadas,
            5,
        )

    def test_separa_modelos_diferentes(self):

        self.registrar()

        self.registrar(
            self.criar_outro_modelo()
        )

        resultado = self.obter_metricas()

        self.assertEqual(
            len(resultado),
            2,
        )

        self.assertEqual(
            {item.modelo for item in resultado},
            {"modelo-a", "modelo-b"},
        )

    def test_separa_provedores_diferentes(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            provedor="outro-provedor",
        )

        self.registrar(chamada)

        resultado = self.obter_metricas()

        self.assertEqual(
            len(resultado),
            2,
        )

        self.assertEqual(
            {item.provedor for item in resultado},
            {"gemini", "outro-provedor"},
        )

    def test_soma_todas_as_categorias_tokens(self):

        for _ in range(3):

            self.registrar()

        metricas = self.obter_metricas()[0]

        esperados = {
            "tokens_entrada": 3000,
            "tokens_saida": 600,
            "tokens_total": 3900,
            "tokens_pensamento": 300,
            "tokens_cache": 0,
        }

        for campo, esperado in esperados.items():

            with self.subTest(campo=campo):

                self.assertEqual(
                    getattr(metricas, campo),
                    esperado,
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

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.tokens_cache,
            1000,
        )

    def test_nao_mistura_tokens_de_modelos(self):

        self.registrar()

        chamada = replace(
            self.criar_outro_modelo(),
            consumo=mi.ConsumoTokens(
                tokens_total=2700
            ),
        )

        self.registrar(chamada)

        resultado = {
            item.modelo: item
            for item in self.obter_metricas()
        }

        self.assertEqual(
            resultado["modelo-a"].tokens_total,
            1300,
        )

        self.assertEqual(
            resultado["modelo-b"].tokens_total,
            2700,
        )

    def test_contabiliza_sucessos_e_erros(self):

        self.registrar()
        self.registrar()

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()[0]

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

    def test_taxa_sucesso_por_modelo(self):

        for _ in range(3):

            self.registrar()

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.taxa_sucesso,
            75.0,
        )

    def test_taxa_erros_por_modelo(self):

        self.registrar()

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.taxa_erros,
            50.0,
        )

    def test_modelo_com_apenas_erros(self):

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.taxa_sucesso,
            0.0,
        )

        self.assertEqual(
            metricas.taxa_erros,
            100.0,
        )

    def test_cobertura_metadados(self):

        self.registrar()
        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.chamadas_com_metadados,
            2,
        )

        self.assertEqual(
            metricas.chamadas_sem_metadados,
            2,
        )

        self.assertEqual(
            metricas.cobertura_metadados,
            50.0,
        )

    def test_cobertura_total_tokens(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=500
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.cobertura_metadados,
            100.0,
        )

        self.assertEqual(
            metricas.cobertura_total_tokens,
            50.0,
        )

    def test_zero_tokens_e_metadado_conhecido(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=0
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.chamadas_com_total_tokens,
            1,
        )

        self.assertEqual(
            metricas.media_tokens_por_chamada,
            0.0,
        )

    def test_media_tokens_por_modelo(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=2700
            ),
        )

        self.registrar(chamada)

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.media_tokens_por_chamada,
            2000.0,
        )

    def test_media_ignora_tokens_desconhecidos(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.total_chamadas,
            3,
        )

        self.assertEqual(
            metricas.media_tokens_por_chamada,
            1300.0,
        )

    def test_media_sem_total_conhecido(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        metricas = self.obter_metricas()[0]

        self.assertIsNone(
            metricas.media_tokens_por_chamada
        )

    def test_participacao_chamadas(self):

        for _ in range(3):

            self.registrar()

        self.registrar(
            self.criar_outro_modelo()
        )

        resultado = {
            item.modelo: item
            for item in self.obter_metricas()
        }

        self.assertEqual(
            resultado["modelo-a"]
            .participacao_chamadas,
            75.0,
        )

        self.assertEqual(
            resultado["modelo-b"]
            .participacao_chamadas,
            25.0,
        )

    def test_participacao_tokens(self):

        chamada_a = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=3000
            ),
        )

        chamada_b = replace(
            self.criar_outro_modelo(),
            consumo=mi.ConsumoTokens(
                tokens_total=1000
            ),
        )

        self.registrar(chamada_a)
        self.registrar(chamada_b)

        resultado = {
            item.modelo: item
            for item in self.obter_metricas()
        }

        self.assertEqual(
            resultado["modelo-a"]
            .participacao_tokens,
            75.0,
        )

        self.assertEqual(
            resultado["modelo-b"]
            .participacao_tokens,
            25.0,
        )

    def test_participacao_sem_tokens_conhecidos(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro(
                modelo="modelo-b"
            )
        )

        resultado = self.obter_metricas()

        for item in resultado:

            self.assertEqual(
                item.participacao_tokens,
                0.0,
            )

    def test_modelo_unico_participacao_integral(self):

        self.registrar()

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.participacao_chamadas,
            100.0,
        )

        self.assertEqual(
            metricas.participacao_tokens,
            100.0,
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
            empresa[0].total_chamadas,
            1,
        )

        self.assertEqual(
            outra_empresa[0].total_chamadas,
            4,
        )

    def test_participacao_nao_considera_outra_empresa(
        self,
    ):

        self.registrar()

        self.registrar(
            self.criar_outro_modelo(),
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        resultado = self.obter_metricas()

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].participacao_tokens,
            100.0,
        )

    def test_filtro_por_usuario(self):

        self.registrar()

        for _ in range(3):

            self.registrar(
                self.criar_outro_modelo(),
                usuario_id=self.segundo_usuario_id,
            )

        resultado = self.obter_metricas(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].modelo,
            "modelo-b",
        )

        self.assertEqual(
            resultado[0].total_chamadas,
            3,
        )

        self.assertEqual(
            resultado[0].usuario_id,
            self.segundo_usuario_id,
        )

    def test_usuario_sem_chamadas(self):

        self.registrar()

        resultado = self.obter_metricas(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            resultado,
            (),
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
            empresa[0].total_chamadas,
            2,
        )

        self.assertEqual(
            usuario[0].total_chamadas,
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

        metricas = self.obter_metricas()[0]

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.periodo.identificador,
            "todo_historico",
        )

    def test_periodo_exclui_modelos_antigos(self):

        self.registrar()

        self.registrar(
            self.criar_outro_modelo(),
            data=self.referencia
            - timedelta(days=30),
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        resultado = self.obter_metricas(
            periodo=periodo
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].modelo,
            "modelo-a",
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
        )[0]

        self.assertEqual(
            metricas.total_chamadas,
            2,
        )

        self.assertEqual(
            metricas.tokens_total,
            2600,
        )

    def test_combina_usuario_e_periodo(self):

        self.registrar()

        self.registrar(
            self.criar_outro_modelo(),
            usuario_id=self.segundo_usuario_id,
        )

        self.registrar(
            usuario_id=self.segundo_usuario_id,
            data=self.referencia
            - timedelta(days=30),
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        resultado = self.obter_metricas(
            usuario_id=self.segundo_usuario_id,
            periodo=periodo,
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].modelo,
            "modelo-b",
        )

        self.assertEqual(
            resultado[0].total_chamadas,
            1,
        )

    def test_rejeita_periodo_invalido(self):

        with self.assertRaises(
            ErroMetricasCorporativas
        ):

            self.obter_metricas(
                periodo="hoje"
            )

    def test_ordenacao_por_quantidade_chamadas(self):

        self.registrar()

        for _ in range(3):

            self.registrar(
                self.criar_outro_modelo()
            )

        resultado = self.obter_metricas()

        self.assertEqual(
            resultado[0].modelo,
            "modelo-b",
        )

        self.assertEqual(
            resultado[1].modelo,
            "modelo-a",
        )

    def test_desempate_ordenacao_alfabetica(self):

        self.registrar(
            self.criar_outro_modelo()
        )

        self.registrar()

        resultado = self.obter_metricas()

        self.assertEqual(
            resultado[0].modelo,
            "modelo-a",
        )

        self.assertEqual(
            resultado[1].modelo,
            "modelo-b",
        )

    def test_dicionario_para_painel(self):

        self.registrar()

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo=periodo
        )[0]

        dados = mm.metricas_modelo_para_dicionario(
            metricas
        )

        self.assertEqual(
            dados["provedor"],
            "gemini",
        )

        self.assertEqual(
            dados["modelo"],
            "modelo-a",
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
            dados["participacao_tokens"],
            100.0,
        )

        self.assertEqual(
            dados["periodo"]["identificador"],
            "hoje",
        )

    def test_conversao_para_tabela(self):

        self.registrar()

        self.registrar(
            self.criar_outro_modelo()
        )

        dados = mm.metricas_modelos_para_tabela(
            self.obter_metricas()
        )

        self.assertIsInstance(
            dados,
            list,
        )

        self.assertEqual(
            len(dados),
            2,
        )

        self.assertTrue(
            all(
                isinstance(item, dict)
                for item in dados
            )
        )

    def test_conversao_tabela_vazia(self):

        self.assertEqual(
            mm.metricas_modelos_para_tabela(()),
            [],
        )

    def test_consistencia_com_total_empresa(self):

        self.registrar()
        self.registrar()

        self.registrar(
            self.criar_outro_modelo()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            usuario_id=None
        )

        modelos = self.obter_metricas()

        empresa = self.obter_metricas_empresa()

        campos = (
            "total_chamadas",
            "chamadas_sucesso",
            "chamadas_erro",
            "chamadas_com_metadados",
            "chamadas_sem_metadados",
            "chamadas_com_total_tokens",
            "tokens_entrada",
            "tokens_saida",
            "tokens_total",
            "tokens_pensamento",
            "tokens_cache",
        )

        for campo in campos:

            with self.subTest(campo=campo):

                self.assertEqual(
                    sum(
                        getattr(item, campo)
                        for item in modelos
                    ),
                    getattr(empresa, campo),
                )

    def test_consistencia_com_total_filtrado(self):

        self.registrar()

        self.registrar(
            self.criar_outro_modelo(),
            usuario_id=self.segundo_usuario_id,
        )

        self.registrar(
            usuario_id=self.segundo_usuario_id,
            data=self.referencia
            - timedelta(days=30),
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        filtros = {
            "usuario_id": self.segundo_usuario_id,
            "periodo": periodo,
        }

        modelos = self.obter_metricas(
            **filtros
        )

        consolidado = self.obter_metricas_empresa(
            **filtros
        )

        self.assertEqual(
            sum(
                item.total_chamadas
                for item in modelos
            ),
            consolidado.total_chamadas,
        )

        self.assertEqual(
            sum(
                item.tokens_total
                for item in modelos
            ),
            consolidado.tokens_total,
        )


if __name__ == "__main__":
    unittest.main()