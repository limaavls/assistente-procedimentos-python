import unittest

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import banco
import cobertura_tokens_ia as ct
import monitoramento_ia as mi
import metricas_utilizacao_ia as mu
import metricas_modelos_ia as mm
import persistencia_utilizacao_ia as pu
import periodos_metricas as pm

from metricas_corporativas import (
    ErroMetricasCorporativas,
)

from modelos import Empresa, Usuario


class TestCoberturaTokensIA(unittest.TestCase):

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

    def obter_cobertura(self, **alteracoes):

        argumentos = {
            "empresa_id": self.empresa_id,
        }

        argumentos.update(alteracoes)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return ct.gerar_cobertura_tokens_ia(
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

        cobertura = self.obter_cobertura()

        self.assertEqual(
            cobertura.total_chamadas,
            0,
        )

        self.assertEqual(
            cobertura.cobertura_integral,
            0.0,
        )

        self.assertFalse(
            cobertura.cobertura_completa
        )

    def test_retorna_cinco_categorias(self):

        cobertura = self.obter_cobertura()

        self.assertEqual(
            len(cobertura.categorias),
            5,
        )

        self.assertEqual(
            tuple(
                item.categoria
                for item in cobertura.categorias
            ),
            ct.CATEGORIAS_TOKENS,
        )

    def test_situacao_sem_chamadas(self):

        cobertura = self.obter_cobertura()

        for categoria in cobertura.categorias:

            self.assertEqual(
                categoria.situacao,
                "sem_chamadas",
            )

            self.assertFalse(
                categoria.possui_dados
            )

            self.assertIsNone(
                categoria.media_tokens_conhecidos
            )

    def test_cobertura_integral_completa(self):

        self.registrar()

        cobertura = self.obter_cobertura()

        self.assertTrue(
            cobertura.cobertura_completa
        )

        self.assertEqual(
            cobertura.cobertura_integral,
            100.0,
        )

        self.assertEqual(
            cobertura.chamadas_com_todas_categorias,
            1,
        )

        self.assertEqual(
            cobertura.chamadas_com_categorias_ausentes,
            0,
        )

    def test_todas_categorias_completas(self):

        self.registrar()

        cobertura = self.obter_cobertura()

        for categoria in cobertura.categorias:

            self.assertTrue(
                categoria.cobertura_completa
            )

            self.assertEqual(
                categoria.cobertura_percentual,
                100.0,
            )

            self.assertEqual(
                categoria.situacao,
                "completa",
            )

    def test_tokens_entrada_conhecidos(self):

        self.registrar()

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_entrada")
        )

        self.assertEqual(
            categoria.tokens_conhecidos,
            1000,
        )

    def test_tokens_saida_conhecidos(self):

        self.registrar()

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_saida")
        )

        self.assertEqual(
            categoria.tokens_conhecidos,
            200,
        )

    def test_total_tokens_conhecidos(self):

        self.registrar()

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_total")
        )

        self.assertEqual(
            categoria.tokens_conhecidos,
            1300,
        )

    def test_tokens_pensamento_conhecidos(self):

        self.registrar()

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_pensamento")
        )

        self.assertEqual(
            categoria.tokens_conhecidos,
            100,
        )

    def test_zero_tokens_cache_e_conhecido(self):

        self.registrar()

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_cache")
        )

        self.assertEqual(
            categoria.tokens_conhecidos,
            0,
        )

        self.assertTrue(
            categoria.possui_dados
        )

        self.assertEqual(
            categoria.cobertura_percentual,
            100.0,
        )

        self.assertEqual(
            categoria.media_tokens_conhecidos,
            0.0,
        )

    def test_chamada_sem_metadados(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        cobertura = self.obter_cobertura()

        self.assertEqual(
            cobertura.total_chamadas,
            1,
        )

        self.assertEqual(
            cobertura.chamadas_com_todas_categorias,
            0,
        )

        self.assertEqual(
            cobertura.chamadas_com_categorias_ausentes,
            1,
        )

        for categoria in cobertura.categorias:

            self.assertEqual(
                categoria.situacao,
                "indisponivel",
            )

            self.assertFalse(
                categoria.possui_dados
            )

    def test_metadados_parciais(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=500,
                tokens_saida=100,
            ),
        )

        self.registrar(chamada)

        cobertura = self.obter_cobertura()

        entrada = cobertura.obter_categoria(
            "tokens_entrada"
        )

        total = cobertura.obter_categoria(
            "tokens_total"
        )

        self.assertEqual(
            entrada.cobertura_percentual,
            100.0,
        )

        self.assertEqual(
            total.cobertura_percentual,
            0.0,
        )

        self.assertFalse(
            cobertura.cobertura_completa
        )

    def test_cobertura_parcial_categoria(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_entrada")
        )

        self.assertEqual(
            categoria.situacao,
            "parcial",
        )

        self.assertEqual(
            categoria.chamadas_com_dados,
            1,
        )

        self.assertEqual(
            categoria.chamadas_sem_dados,
            1,
        )

        self.assertEqual(
            categoria.cobertura_percentual,
            50.0,
        )

    def test_percentual_desconhecido(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_sem_metadados()
        )

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_total")
        )

        self.assertEqual(
            categoria.cobertura_percentual,
            25.0,
        )

        self.assertEqual(
            categoria.percentual_desconhecido,
            75.0,
        )

    def test_media_ignora_valores_desconhecidos(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_total")
        )

        self.assertEqual(
            categoria.media_tokens_conhecidos,
            1300.0,
        )

    def test_media_considera_zero(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=0
            ),
        )

        self.registrar(chamada)

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_total")
        )

        self.assertEqual(
            categoria.chamadas_com_dados,
            2,
        )

        self.assertEqual(
            categoria.media_tokens_conhecidos,
            650.0,
        )

    def test_media_multiplos_valores(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=2700
            ),
        )

        self.registrar(chamada)

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_total")
        )

        self.assertEqual(
            categoria.tokens_conhecidos,
            4000,
        )

        self.assertEqual(
            categoria.media_tokens_conhecidos,
            2000.0,
        )

    def test_media_sem_dados_retorna_none(self):

        self.registrar(
            self.criar_sem_metadados()
        )

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_total")
        )

        self.assertIsNone(
            categoria.media_tokens_conhecidos
        )

    def test_cobertura_integral_parcial(self):

        self.registrar()
        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        cobertura = self.obter_cobertura()

        self.assertEqual(
            cobertura.total_chamadas,
            4,
        )

        self.assertEqual(
            cobertura.chamadas_com_todas_categorias,
            2,
        )

        self.assertEqual(
            cobertura.chamadas_com_categorias_ausentes,
            2,
        )

        self.assertEqual(
            cobertura.cobertura_integral,
            50.0,
        )

    def test_categorias_disponiveis_em_chamadas_distintas(
        self,
    ):

        primeira = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=1000,
                tokens_saida=200,
            ),
        )

        segunda = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=1300,
                tokens_pensamento=100,
                tokens_cache=0,
            ),
        )

        self.registrar(primeira)
        self.registrar(segunda)

        cobertura = self.obter_cobertura()

        self.assertEqual(
            cobertura.chamadas_com_todas_categorias,
            0,
        )

        for categoria in cobertura.categorias:

            self.assertTrue(
                categoria.possui_dados
            )

            self.assertEqual(
                categoria.cobertura_percentual,
                50.0,
            )

    def test_reproduz_primeira_consulta_real(self):

        chamada = replace(
            self.chamada,
            modelo="gemini-3.5-flash-lite",
            consumo=mi.ConsumoTokens(
                tokens_entrada=779,
                tokens_saida=109,
                tokens_total=888,
                tokens_pensamento=None,
                tokens_cache=None,
            ),
        )

        self.registrar(chamada)

        cobertura = self.obter_cobertura()

        esperados = {
            "tokens_entrada": 779,
            "tokens_saida": 109,
            "tokens_total": 888,
        }

        for campo, valor in esperados.items():

            categoria = cobertura.obter_categoria(
                campo
            )

            self.assertEqual(
                categoria.tokens_conhecidos,
                valor,
            )

            self.assertEqual(
                categoria.cobertura_percentual,
                100.0,
            )

        for campo in (
            "tokens_pensamento",
            "tokens_cache",
        ):

            categoria = cobertura.obter_categoria(
                campo
            )

            self.assertFalse(
                categoria.possui_dados
            )

            self.assertIsNone(
                categoria.media_tokens_conhecidos
            )

    def test_chamadas_com_erro_entram_na_cobertura(self):

        self.registrar()
        self.registrar(
            self.criar_chamada_erro()
        )

        cobertura = self.obter_cobertura()

        self.assertEqual(
            cobertura.total_chamadas,
            2,
        )

        self.assertEqual(
            cobertura.cobertura_integral,
            50.0,
        )

    def test_isolamento_entre_empresas(self):

        self.registrar()

        for _ in range(3):

            self.registrar(
                empresa_id=self.outra_empresa_id,
                usuario_id=self.outro_usuario_id,
            )

        cobertura = self.obter_cobertura()

        outra = self.obter_cobertura(
            empresa_id=self.outra_empresa_id
        )

        self.assertEqual(
            cobertura.total_chamadas,
            1,
        )

        self.assertEqual(
            outra.total_chamadas,
            3,
        )

    def test_filtro_por_usuario(self):

        self.registrar()

        self.registrar(
            usuario_id=self.segundo_usuario_id
        )

        cobertura = self.obter_cobertura(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            cobertura.total_chamadas,
            1,
        )

        self.assertEqual(
            cobertura.usuario_id,
            self.segundo_usuario_id,
        )

    def test_usuario_sem_chamadas(self):

        self.registrar()

        cobertura = self.obter_cobertura(
            usuario_id=self.segundo_usuario_id
        )

        self.assertEqual(
            cobertura.total_chamadas,
            0,
        )

    def test_registros_sem_usuario(self):

        self.registrar()

        self.registrar(
            usuario_id=None
        )

        empresa = self.obter_cobertura()

        usuario = self.obter_cobertura(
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

            self.obter_cobertura(
                usuario_id=self.outro_usuario_id
            )

    def test_rejeita_empresa_inexistente(self):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.obter_cobertura(
                empresa_id="empresa-inexistente"
            )

    def test_rejeita_usuario_inexistente(self):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.obter_cobertura(
                usuario_id="usuario-inexistente"
            )

    def test_filtro_por_modelo(self):

        self.registrar()

        outra = replace(
            self.chamada,
            modelo="modelo-b",
        )

        self.registrar(outra)
        self.registrar(outra)

        cobertura = self.obter_cobertura(
            modelo="modelo-b"
        )

        self.assertEqual(
            cobertura.total_chamadas,
            2,
        )

        self.assertEqual(
            cobertura.modelo,
            "modelo-b",
        )

    def test_filtro_por_provedor(self):

        self.registrar()

        outra = replace(
            self.chamada,
            provedor="outro-provedor",
        )

        self.registrar(outra)

        cobertura = self.obter_cobertura(
            provedor="outro-provedor"
        )

        self.assertEqual(
            cobertura.total_chamadas,
            1,
        )

        self.assertEqual(
            cobertura.provedor,
            "outro-provedor",
        )

    def test_combina_provedor_e_modelo(self):

        self.registrar()

        self.registrar(
            replace(
                self.chamada,
                provedor="outro-provedor",
            )
        )

        self.registrar(
            replace(
                self.chamada,
                modelo="modelo-b",
            )
        )

        cobertura = self.obter_cobertura(
            provedor="gemini",
            modelo="modelo-a",
        )

        self.assertEqual(
            cobertura.total_chamadas,
            1,
        )

    def test_normaliza_filtros_textuais(self):

        self.registrar()

        cobertura = self.obter_cobertura(
            provedor="  gemini  ",
            modelo="  modelo-a  ",
        )

        self.assertEqual(
            cobertura.total_chamadas,
            1,
        )

        self.assertEqual(
            cobertura.provedor,
            "gemini",
        )

        self.assertEqual(
            cobertura.modelo,
            "modelo-a",
        )

    def test_rejeita_filtros_invalidos(self):

        filtros = (
            {"provedor": ""},
            {"provedor": "   "},
            {"provedor": 123},
            {"provedor": "a" * 41},
            {"modelo": ""},
            {"modelo": "   "},
            {"modelo": 123},
            {"modelo": "a" * 161},
        )

        for filtro in filtros:

            with self.subTest(filtro=filtro):

                with self.assertRaises(
                    pu.ErroPersistenciaUtilizacaoIA
                ):

                    self.obter_cobertura(
                        **filtro
                    )

    def test_modelo_sem_registros(self):

        self.registrar()

        cobertura = self.obter_cobertura(
            modelo="modelo-inexistente"
        )

        self.assertEqual(
            cobertura.total_chamadas,
            0,
        )

    def test_periodo_padrao(self):

        self.registrar()

        self.registrar(
            data=self.referencia
            - timedelta(days=120)
        )

        cobertura = self.obter_cobertura()

        self.assertEqual(
            cobertura.total_chamadas,
            2,
        )

        self.assertEqual(
            cobertura.periodo.identificador,
            "todo_historico",
        )

    def test_periodo_hoje(self):

        self.registrar()

        self.registrar(
            data=self.referencia
            - timedelta(days=1)
        )

        cobertura = self.obter_cobertura(
            periodo=self.resolver_periodo("hoje")
        )

        self.assertEqual(
            cobertura.total_chamadas,
            1,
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

        cobertura = self.obter_cobertura(
            periodo=periodo
        )

        self.assertEqual(
            cobertura.total_chamadas,
            2,
        )

        self.assertEqual(
            cobertura
            .obter_categoria("tokens_total")
            .tokens_conhecidos,
            2600,
        )

    def test_combina_todos_os_filtros(self):

        self.registrar()

        chamada = replace(
            self.chamada,
            modelo="modelo-b",
        )

        self.registrar(
            chamada,
            usuario_id=self.segundo_usuario_id,
        )

        self.registrar(
            chamada,
            usuario_id=self.segundo_usuario_id,
            data=self.referencia
            - timedelta(days=30),
        )

        self.registrar(
            chamada,
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        cobertura = self.obter_cobertura(
            usuario_id=self.segundo_usuario_id,
            provedor="gemini",
            modelo="modelo-b",
            periodo=self.resolver_periodo("hoje"),
        )

        self.assertEqual(
            cobertura.total_chamadas,
            1,
        )

    def test_rejeita_periodo_invalido(self):

        with self.assertRaises(
            ErroMetricasCorporativas
        ):

            self.obter_cobertura(
                periodo="hoje"
            )

    def test_rejeita_categoria_inexistente(self):

        cobertura = self.obter_cobertura()

        with self.assertRaisesRegex(
            ValueError,
            "Categoria de tokens",
        ):

            cobertura.obter_categoria(
                "categoria-inexistente"
            )

    def test_categoria_para_dicionario(self):

        self.registrar()

        categoria = (
            self.obter_cobertura()
            .obter_categoria("tokens_entrada")
        )

        dados = (
            ct.cobertura_categoria_para_dicionario(
                categoria
            )
        )

        self.assertEqual(
            dados["categoria"],
            "tokens_entrada",
        )

        self.assertEqual(
            dados["tokens_conhecidos"],
            1000,
        )

        self.assertEqual(
            dados["cobertura_percentual"],
            100.0,
        )

        self.assertEqual(
            dados["situacao"],
            "completa",
        )

    def test_cobertura_para_dicionario(self):

        self.registrar()

        cobertura = self.obter_cobertura(
            periodo=self.resolver_periodo("hoje")
        )

        dados = ct.cobertura_tokens_para_dicionario(
            cobertura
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
            dados["cobertura_integral"],
            100.0,
        )

        self.assertEqual(
            len(dados["categorias"]),
            5,
        )

        self.assertEqual(
            dados["periodo"]["identificador"],
            "hoje",
        )

    def test_conversao_para_tabela(self):

        self.registrar()

        cobertura = self.obter_cobertura()

        tabela = ct.cobertura_tokens_para_tabela(
            cobertura
        )

        self.assertEqual(
            len(tabela),
            5,
        )

        self.assertTrue(
            all(
                isinstance(item, dict)
                for item in tabela
            )
        )

    def test_consistencia_com_metricas_consolidadas(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        self.registrar(
            self.criar_chamada_erro()
        )

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=500,
                tokens_total=700,
            ),
        )

        self.registrar(chamada)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            metricas = mu.gerar_metricas_utilizacao_ia(
                sessao,
                empresa_id=self.empresa_id,
            )

        cobertura = self.obter_cobertura()

        self.assertEqual(
            cobertura.total_chamadas,
            metricas.total_chamadas,
        )

        for campo in ct.CATEGORIAS_TOKENS:

            with self.subTest(campo=campo):

                categoria = cobertura.obter_categoria(
                    campo
                )

                self.assertEqual(
                    categoria.tokens_conhecidos,
                    getattr(metricas, campo),
                )

        self.assertEqual(
            cobertura
            .obter_categoria("tokens_total")
            .chamadas_com_dados,

            metricas.chamadas_com_total_tokens,
        )

    def test_consistencia_com_metricas_por_modelo(self):

        self.registrar()

        self.registrar(
            self.criar_sem_metadados()
        )

        outra = replace(
            self.chamada,
            modelo="modelo-b",
        )

        self.registrar(outra)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            modelos = mm.gerar_metricas_modelos_ia(
                sessao,
                empresa_id=self.empresa_id,
            )

        for modelo in modelos:

            cobertura = self.obter_cobertura(
                provedor=modelo.provedor,
                modelo=modelo.modelo,
            )

            self.assertEqual(
                cobertura.total_chamadas,
                modelo.total_chamadas,
            )

            for campo in ct.CATEGORIAS_TOKENS:

                with self.subTest(
                    modelo=modelo.modelo,
                    campo=campo,
                ):

                    self.assertEqual(
                        cobertura
                        .obter_categoria(campo)
                        .tokens_conhecidos,

                        getattr(modelo, campo),
                    )


if __name__ == "__main__":
    unittest.main()