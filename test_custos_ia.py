import unittest
import json

from dataclasses import replace
from datetime import date
from decimal import Decimal

import custos_ia as ci
import tarifas_ia as ti
import monitoramento_ia as mi


class TestCustosIA(unittest.TestCase):

    def setUp(self):

        self.referencia = date(
            2026, 11, 27
        )

        self.tarifa = ti.TarifaModeloIA(
            provedor="gemini",
            modelo="modelo-teste",
            preco_entrada=Decimal("0.30"),
            preco_saida=Decimal("2.50"),
            preco_pensamento=Decimal("2.50"),
            preco_cache=Decimal("0.03"),
            vigencia_inicio=date(
                2026, 11, 1
            ),
            data_verificacao=self.referencia,
            fonte=ti.FONTE_OFICIAL_GEMINI,
        )

        self.consumo = mi.ConsumoTokens(
            tokens_entrada=1000,
            tokens_saida=200,
            tokens_total=1300,
            tokens_pensamento=100,
            tokens_cache=500,
        )

        self.chamada = mi.RegistroChamadaIA(
            provedor="gemini",
            modelo="modelo-teste",
            sucesso=True,
            duracao_ms=1500.0,
            consumo=self.consumo,
        )

    def calcular(self, **alteracoes):

        argumentos = {
            "consumo": self.consumo,
            "tarifa": self.tarifa,
            "data_referencia": self.referencia,
        }

        argumentos.update(alteracoes)

        return ci.calcular_custo_com_tarifa(
            **argumentos
        )

    def calcular_chamada(self, **alteracoes):

        argumentos = {
            "chamada": self.chamada,
            "data_referencia": self.referencia,
            "tarifas": (self.tarifa,),
        }

        argumentos.update(alteracoes)

        return ci.calcular_custo_chamada(
            **argumentos
        )

    def test_calcula_um_milhao_de_tokens(self):

        resultado = ci.calcular_custo_tokens(
            1000000,
            Decimal("0.30"),
        )

        self.assertEqual(
            resultado,
            Decimal("0.30"),
        )

    def test_calcula_um_token(self):

        resultado = ci.calcular_custo_tokens(
            1,
            Decimal("0.30"),
        )

        self.assertEqual(
            resultado,
            Decimal("0.00000030"),
        )

    def test_calcula_mil_tokens(self):

        resultado = ci.calcular_custo_tokens(
            1000,
            Decimal("0.30"),
        )

        self.assertEqual(
            resultado,
            Decimal("0.0003"),
        )

    def test_zero_tokens_custo_zero(self):

        self.assertEqual(
            ci.calcular_custo_tokens(
                0,
                Decimal("2.50"),
            ),
            Decimal("0"),
        )

    def test_zero_tokens_sem_tarifa(self):

        self.assertEqual(
            ci.calcular_custo_tokens(
                0,
                None,
            ),
            Decimal("0"),
        )

    def test_tarifa_zero_com_tokens_conhecidos(self):

        self.assertEqual(
            ci.calcular_custo_tokens(
                1000000,
                Decimal("0"),
            ),
            Decimal("0"),
        )

    def test_tarifa_zero_com_tokens_desconhecidos(self):

        self.assertEqual(
            ci.calcular_custo_tokens(
                None,
                Decimal("0"),
            ),
            Decimal("0"),
        )

    def test_tokens_desconhecidos(self):

        self.assertIsNone(
            ci.calcular_custo_tokens(
                None,
                Decimal("0.30"),
            )
        )

    def test_preco_desconhecido(self):

        self.assertIsNone(
            ci.calcular_custo_tokens(
                1000,
                None,
            )
        )

    def test_tokens_e_preco_desconhecidos(self):

        self.assertIsNone(
            ci.calcular_custo_tokens(
                None,
                None,
            )
        )

    def test_rejeita_quantidades_invalidas(self):

        for valor in (
            -1,
            True,
            False,
            10.5,
            "1000",
            [],
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ci.ErroCustosIA
                ):

                    ci.calcular_custo_tokens(
                        valor,
                        Decimal("0.30"),
                    )

    def test_rejeita_precos_invalidos(self):

        for valor in (
            Decimal("-0.30"),
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
            0.30,
            "0.30",
            True,
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ci.ErroCustosIA
                ):

                    ci.calcular_custo_tokens(
                        1000,
                        valor,
                    )

    def test_preserva_precisao_decimal(self):

        resultado = ci.calcular_custo_tokens(
            1,
            Decimal("0.123456789123456789"),
        )

        self.assertEqual(
            resultado,
            Decimal(
                "0.000000123456789123456789"
            ),
        )

    def test_calcula_quantidade_elevada(self):

        resultado = ci.calcular_custo_tokens(
            1000000000000,
            Decimal("0.30"),
        )

        self.assertEqual(
            resultado,
            Decimal("300000"),
        )

    def test_calcula_limite_bigint(self):

        resultado = ci.calcular_custo_tokens(
            9223372036854775807,
            Decimal("1.00"),
        )

        self.assertEqual(
            resultado,
            Decimal(
                "9223372036854.775807"
            ),
        )

    def test_rejeita_consumo_invalido(self):

        with self.assertRaises(
            ci.ErroCustosIA
        ):

            self.calcular(
                consumo=object()
            )

    def test_rejeita_campos_de_consumo_invalidos(self):

        campos = (
            "tokens_entrada",
            "tokens_saida",
            "tokens_total",
            "tokens_pensamento",
            "tokens_cache",
        )

        for campo in campos:

            for valor in (
                -1,
                True,
                1.5,
                "100",
            ):

                with self.subTest(
                    campo=campo,
                    valor=valor,
                ):

                    consumo = replace(
                        self.consumo,
                        **{campo: valor},
                    )

                    with self.assertRaises(
                        ci.ErroCustosIA
                    ):

                        self.calcular(
                            consumo=consumo
                        )

    def test_rejeita_tarifa_invalida(self):

        with self.assertRaises(
            ci.ErroCustosIA
        ):

            self.calcular(
                tarifa=object()
            )

    def test_desconta_cache_da_entrada(self):

        resultado = (
            ci.calcular_tokens_entrada_sem_cache(
                self.consumo,
                self.tarifa,
            )
        )

        self.assertEqual(
            resultado,
            500,
        )

    def test_cache_nao_incluido_na_entrada(self):

        tarifa = replace(
            self.tarifa,
            cache_incluido_na_entrada=False,
        )

        resultado = (
            ci.calcular_tokens_entrada_sem_cache(
                self.consumo,
                tarifa,
            )
        )

        self.assertEqual(
            resultado,
            1000,
        )

    def test_cache_zero_preserva_entrada(self):

        consumo = replace(
            self.consumo,
            tokens_cache=0,
        )

        resultado = (
            ci.calcular_tokens_entrada_sem_cache(
                consumo,
                self.tarifa,
            )
        )

        self.assertEqual(
            resultado,
            1000,
        )

    def test_toda_entrada_em_cache(self):

        consumo = replace(
            self.consumo,
            tokens_cache=1000,
        )

        resultado = (
            ci.calcular_tokens_entrada_sem_cache(
                consumo,
                self.tarifa,
            )
        )

        self.assertEqual(
            resultado,
            0,
        )

    def test_cache_desconhecido(self):

        consumo = replace(
            self.consumo,
            tokens_cache=None,
        )

        resultado = (
            ci.calcular_tokens_entrada_sem_cache(
                consumo,
                self.tarifa,
            )
        )

        self.assertIsNone(resultado)

    def test_entrada_desconhecida(self):

        consumo = replace(
            self.consumo,
            tokens_entrada=None,
        )

        resultado = (
            ci.calcular_tokens_entrada_sem_cache(
                consumo,
                self.tarifa,
            )
        )

        self.assertIsNone(resultado)

    def test_rejeita_cache_superior_a_entrada(self):

        consumo = replace(
            self.consumo,
            tokens_cache=1001,
        )

        with self.assertRaisesRegex(
            ci.ErroCustosIA,
            "cache não podem superar",
        ):

            self.calcular(
                consumo=consumo
            )

    def test_calcula_custo_entrada_sem_cache(self):

        custo = self.calcular()

        self.assertEqual(
            custo.custo_entrada,
            Decimal("0.000150"),
        )

    def test_calcula_custo_saida(self):

        custo = self.calcular()

        self.assertEqual(
            custo.custo_saida,
            Decimal("0.000500"),
        )

    def test_calcula_custo_pensamento(self):

        custo = self.calcular()

        self.assertEqual(
            custo.custo_pensamento,
            Decimal("0.000250"),
        )

    def test_calcula_custo_cache(self):

        custo = self.calcular()

        self.assertEqual(
            custo.custo_cache,
            Decimal("0.000015"),
        )

    def test_calcula_custo_total(self):

        custo = self.calcular()

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.000915"),
        )

    def test_custo_determinado(self):

        custo = self.calcular()

        self.assertTrue(
            custo.custo_determinado
        )

        self.assertTrue(
            custo.possui_tarifa
        )

        self.assertEqual(
            custo.situacao,
            "estimado",
        )

        self.assertEqual(
            custo.motivos,
            (),
        )

    def test_nao_duplica_tokens_de_cache(self):

        consumo = replace(
            self.consumo,
            tokens_entrada=1000,
            tokens_saida=0,
            tokens_pensamento=0,
            tokens_cache=500,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.000165"),
        )

    def test_cache_cobrado_separadamente(self):

        tarifa = replace(
            self.tarifa,
            cache_incluido_na_entrada=False,
        )

        custo = self.calcular(
            tarifa=tarifa
        )

        self.assertEqual(
            custo.custo_entrada,
            Decimal("0.000300"),
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.001065"),
        )

    def test_pensamento_incluido_na_saida(self):

        tarifa = replace(
            self.tarifa,
            pensamento_incluido_na_saida=True,
        )

        custo = self.calcular(
            tarifa=tarifa
        )

        self.assertEqual(
            custo.custo_pensamento,
            Decimal("0"),
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.000665"),
        )

    def test_pensamento_desconhecido_ja_incluido_na_saida(
        self,
    ):

        tarifa = replace(
            self.tarifa,
            pensamento_incluido_na_saida=True,
        )

        consumo = replace(
            self.consumo,
            tokens_pensamento=None,
        )

        custo = self.calcular(
            tarifa=tarifa,
            consumo=consumo,
        )

        self.assertTrue(
            custo.custo_determinado
        )

        self.assertEqual(
            custo.custo_pensamento,
            Decimal("0"),
        )

    def test_rejeita_pensamento_superior_a_saida(self):

        tarifa = replace(
            self.tarifa,
            pensamento_incluido_na_saida=True,
        )

        consumo = replace(
            self.consumo,
            tokens_pensamento=300,
            tokens_saida=200,
        )

        with self.assertRaisesRegex(
            ci.ErroCustosIA,
            "pensamento não podem superar",
        ):

            self.calcular(
                tarifa=tarifa,
                consumo=consumo,
            )

    def test_pensamento_adicional_superior_a_saida(self):

        consumo = replace(
            self.consumo,
            tokens_pensamento=500,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertEqual(
            custo.custo_pensamento,
            Decimal("0.001250"),
        )

    def test_todos_tokens_zero(self):

        consumo = mi.ConsumoTokens(
            tokens_entrada=0,
            tokens_saida=0,
            tokens_total=0,
            tokens_pensamento=0,
            tokens_cache=0,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertTrue(
            custo.custo_determinado
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0"),
        )

    def test_entrada_zero_com_cache_desconhecido(self):

        consumo = mi.ConsumoTokens(
            tokens_entrada=0,
            tokens_saida=0,
            tokens_pensamento=0,
            tokens_cache=None,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertEqual(
            custo.custo_entrada,
            Decimal("0"),
        )

        self.assertEqual(
            custo.custo_cache,
            Decimal("0"),
        )

        self.assertTrue(
            custo.custo_determinado
        )

    def test_tarifa_totalmente_gratuita(self):

        tarifa = replace(
            self.tarifa,
            preco_entrada=Decimal("0"),
            preco_saida=Decimal("0"),
            preco_pensamento=Decimal("0"),
            preco_cache=Decimal("0"),
        )

        custo = self.calcular(
            tarifa=tarifa,
            consumo=mi.ConsumoTokens(),
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0"),
        )

    def test_cache_com_tarifa_desconhecida(self):

        tarifa = replace(
            self.tarifa,
            preco_cache=None,
        )

        custo = self.calcular(
            tarifa=tarifa
        )

        self.assertIsNone(
            custo.custo_cache
        )

        self.assertIsNone(
            custo.custo_total_usd
        )

        self.assertIn(
            "custo_cache_indeterminado",
            custo.motivos,
        )

    def test_cache_zero_sem_tarifa_cache(self):

        tarifa = replace(
            self.tarifa,
            preco_cache=None,
        )

        consumo = replace(
            self.consumo,
            tokens_cache=0,
        )

        custo = self.calcular(
            tarifa=tarifa,
            consumo=consumo,
        )

        self.assertTrue(
            custo.custo_determinado
        )

        self.assertEqual(
            custo.custo_cache,
            Decimal("0"),
        )

    def test_cache_desconhecido_indetermina_entrada(self):

        consumo = replace(
            self.consumo,
            tokens_cache=None,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertIsNone(
            custo.custo_entrada
        )

        self.assertIsNone(
            custo.custo_total_usd
        )

        self.assertIn(
            "custo_entrada_indeterminado",
            custo.motivos,
        )

        self.assertIn(
            "custo_cache_indeterminado",
            custo.motivos,
        )

    def test_saida_desconhecida(self):

        consumo = replace(
            self.consumo,
            tokens_saida=None,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertIsNone(
            custo.custo_saida
        )

        self.assertIn(
            "custo_saida_indeterminado",
            custo.motivos,
        )

    def test_pensamento_desconhecido(self):

        consumo = replace(
            self.consumo,
            tokens_pensamento=None,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertIsNone(
            custo.custo_pensamento
        )

        self.assertIn(
            "custo_pensamento_indeterminado",
            custo.motivos,
        )

    def test_preserva_componentes_conhecidos(self):

        consumo = replace(
            self.consumo,
            tokens_cache=None,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertIsNone(
            custo.custo_total_usd
        )

        self.assertEqual(
            custo.custo_saida,
            Decimal("0.000500"),
        )

        self.assertEqual(
            custo.custo_pensamento,
            Decimal("0.000250"),
        )

    def test_consumo_totalmente_desconhecido(self):

        custo = self.calcular(
            consumo=mi.ConsumoTokens()
        )

        self.assertEqual(
            custo.situacao,
            "indeterminado",
        )

        self.assertFalse(
            custo.custo_determinado
        )

        self.assertEqual(
            len(custo.motivos),
            4,
        )

    def test_total_tokens_nao_e_cobrado_separadamente(self):

        primeiro = self.calcular()

        consumo = replace(
            self.consumo,
            tokens_total=999999,
        )

        segundo = self.calcular(
            consumo=consumo
        )

        self.assertEqual(
            primeiro.custo_total_usd,
            segundo.custo_total_usd,
        )

    def test_total_tokens_ausente_nao_impede_calculo(self):

        consumo = replace(
            self.consumo,
            tokens_total=None,
        )

        custo = self.calcular(
            consumo=consumo
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.000915"),
        )

    def test_rejeita_tarifa_antes_da_vigencia(self):

        with self.assertRaisesRegex(
            ci.ErroCustosIA,
            "não está vigente",
        ):

            self.calcular(
                data_referencia=date(
                    2026, 10, 31
                )
            )

    def test_rejeita_tarifa_apos_vigencia(self):

        tarifa = replace(
            self.tarifa,
            vigencia_fim=date(
                2026, 12, 1
            ),
        )

        with self.assertRaises(
            ci.ErroCustosIA
        ):

            self.calcular(
                tarifa=tarifa,
                data_referencia=date(
                    2026, 12, 1
                ),
            )

    def test_localiza_tarifa_da_chamada(self):

        custo = self.calcular_chamada()

        self.assertEqual(
            custo.tarifa,
            self.tarifa,
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.000915"),
        )

    def test_modelo_sem_tarifa(self):

        chamada = replace(
            self.chamada,
            modelo="modelo-inexistente",
        )

        custo = self.calcular_chamada(
            chamada=chamada
        )

        self.assertFalse(
            custo.possui_tarifa
        )

        self.assertIsNone(
            custo.custo_total_usd
        )

        self.assertEqual(
            custo.situacao,
            "sem_tarifa",
        )

        self.assertIn(
            "tarifa_nao_encontrada",
            custo.motivos,
        )

    def test_provedor_sem_tarifa(self):

        chamada = replace(
            self.chamada,
            provedor="outro-provedor",
        )

        custo = self.calcular_chamada(
            chamada=chamada
        )

        self.assertEqual(
            custo.situacao,
            "sem_tarifa",
        )

    def test_modalidade_sem_tarifa(self):

        custo = self.calcular_chamada(
            modalidade="batch"
        )

        self.assertEqual(
            custo.situacao,
            "sem_tarifa",
        )

    def test_plano_sem_tarifa(self):

        custo = self.calcular_chamada(
            plano="gratuito"
        )

        self.assertEqual(
            custo.situacao,
            "sem_tarifa",
        )

    def test_catalogo_vazio(self):

        custo = self.calcular_chamada(
            tarifas=()
        )

        self.assertIsNone(
            custo.custo_total_usd
        )

        self.assertFalse(
            custo.possui_tarifa
        )

    def test_chamada_com_erro_nao_presume_custo_zero(self):

        chamada = replace(
            self.chamada,
            sucesso=False,
            consumo=mi.ConsumoTokens(),
            tipo_erro="ErroAPI",
            codigo_erro=429,
        )

        custo = self.calcular_chamada(
            chamada=chamada
        )

        self.assertIsNone(
            custo.custo_total_usd
        )

        self.assertEqual(
            custo.situacao,
            "indeterminado",
        )

    def test_chamada_com_erro_e_tokens_conhecidos(self):

        chamada = replace(
            self.chamada,
            sucesso=False,
            tipo_erro="ErroAPI",
            codigo_erro=500,
        )

        custo = self.calcular_chamada(
            chamada=chamada
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.000915"),
        )

    def test_rejeita_chamada_invalida(self):

        with self.assertRaises(
            ci.ErroCustosIA
        ):

            self.calcular_chamada(
                chamada=object()
            )

    def test_utiliza_tarifa_historica(self):

        antiga = replace(
            self.tarifa,
            preco_entrada=Decimal("0.20"),
            vigencia_inicio=date(
                2026, 10, 1
            ),
            vigencia_fim=date(
                2026, 11, 1
            ),
        )

        custo = self.calcular_chamada(
            data_referencia=date(
                2026, 10, 15
            ),
            tarifas=(
                antiga,
                self.tarifa,
            ),
        )

        self.assertEqual(
            custo.tarifa,
            antiga,
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.000865"),
        )

    def test_primeira_consulta_real_sem_tarifa_historica(self):

        chamada = replace(
            self.chamada,
            modelo="gemini-3.5-flash-lite",
            consumo=mi.ConsumoTokens(
                tokens_entrada=779,
                tokens_saida=109,
                tokens_total=888,
            ),
        )

        custo = ci.calcular_custo_chamada(
            chamada=chamada,
            data_referencia=date(
                2026, 11, 26
            ),
        )

        self.assertEqual(
            custo.situacao,
            "sem_tarifa",
        )

    def test_primeira_consulta_com_metadados_incompletos(self):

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

        custo = ci.calcular_custo_chamada(
            chamada=chamada,
            data_referencia=self.referencia,
        )

        self.assertTrue(
            custo.possui_tarifa
        )

        self.assertIsNone(
            custo.custo_total_usd
        )

        self.assertEqual(
            custo.situacao,
            "indeterminado",
        )

    def test_simulacao_primeira_consulta_sem_cache(self):

        chamada = replace(
            self.chamada,
            modelo="gemini-3.5-flash-lite",
            consumo=mi.ConsumoTokens(
                tokens_entrada=779,
                tokens_saida=109,
                tokens_total=888,
                tokens_pensamento=0,
                tokens_cache=0,
            ),
        )

        custo = ci.calcular_custo_chamada(
            chamada=chamada,
            data_referencia=self.referencia,
        )

        self.assertEqual(
            custo.custo_total_usd,
            Decimal("0.0005062"),
        )

    def test_serializa_valor_monetario(self):

        valor = Decimal(
            "0.000000123456789"
        )

        resultado = ci.valor_monetario_para_string(
            valor
        )

        self.assertEqual(
            resultado,
            "0.000000123456789",
        )

    def test_serializa_valor_desconhecido(self):

        self.assertIsNone(
            ci.valor_monetario_para_string(
                None
            )
        )

    def test_dicionario_do_custo(self):

        custo = self.calcular()

        dados = ci.custo_chamada_para_dicionario(
            custo
        )

        self.assertEqual(
            dados["moeda"],
            "USD",
        )

        self.assertEqual(
            dados["modelo"],
            "modelo-teste",
        )

        self.assertTrue(
            dados["custo_determinado"]
        )

        self.assertEqual(
            Decimal(
                dados["custo_total_usd"]
            ),
            Decimal("0.000915"),
        )

        self.assertEqual(
            dados["tarifa_plano"],
            "pago",
        )

        self.assertEqual(
            dados["tarifa_modalidade"],
            "standard",
        )

    def test_dicionario_preserva_custo_indeterminado(self):

        custo = self.calcular(
            consumo=mi.ConsumoTokens()
        )

        dados = ci.custo_chamada_para_dicionario(
            custo
        )

        self.assertIsNone(
            dados["custo_total_usd"]
        )

        self.assertFalse(
            dados["custo_determinado"]
        )

        self.assertEqual(
            dados["situacao"],
            "indeterminado",
        )

    def test_dicionario_sem_tarifa(self):

        custo = self.calcular_chamada(
            tarifas=()
        )

        dados = ci.custo_chamada_para_dicionario(
            custo
        )

        self.assertIsNone(
            dados["tarifa_vigencia_inicio"]
        )

        self.assertIsNone(
            dados["tarifa_modalidade"]
        )

        self.assertIsNone(
            dados["tarifa_plano"]
        )

    def test_serializacao_json_preserva_precisao(self):

        custo = self.calcular()

        dados = ci.custo_chamada_para_dicionario(
            custo
        )

        serializado = json.dumps(dados)

        recuperado = json.loads(
            serializado
        )

        self.assertEqual(
            Decimal(
                recuperado["custo_total_usd"]
            ),
            custo.custo_total_usd,
        )


if __name__ == "__main__":
    unittest.main()