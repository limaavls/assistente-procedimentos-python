import unittest
import json

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal, localcontext

import conversao_monetaria_ia as cm
import custos_ia as ci
import tarifas_ia as ti
import monitoramento_ia as mi
import metricas_custos_ia as mc


class TestConversaoMonetariaIA(unittest.TestCase):

    def setUp(self):

        self.referencia = date(2026, 11, 27)

        self.cotacao = cm.CotacaoCambial(
            valor=Decimal("5.50"),
            data_referencia=self.referencia,
            fonte="Cotação fictícia de teste",
        )

        self.tarifa = ti.TarifaModeloIA(
            provedor="gemini",
            modelo="modelo-teste",
            preco_entrada=Decimal("0.30"),
            preco_saida=Decimal("2.50"),
            preco_pensamento=Decimal("2.50"),
            preco_cache=Decimal("0.03"),
            vigencia_inicio=date(2026, 11, 1),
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

        self.custo = ci.calcular_custo_com_tarifa(
            consumo=self.consumo,
            tarifa=self.tarifa,
            data_referencia=self.referencia,
        )

        self.metricas = mc.MetricasCustosIA(
            empresa_id="empresa-teste",
            total_chamadas=100000,
            chamadas_sucesso=100000,
            chamadas_com_tarifa=100000,
            chamadas_custo_determinado=100000,
            custo_entrada_usd=Decimal("15.00"),
            custo_saida_usd=Decimal("50.00"),
            custo_pensamento_usd=Decimal("25.00"),
            custo_cache_usd=Decimal("1.50"),
            custo_conhecido_usd=Decimal("91.50"),
        )

    def converter_chamada(self, **alteracoes):

        argumentos = {
            "custo": self.custo,
            "cotacao": self.cotacao,
        }

        argumentos.update(alteracoes)

        return cm.converter_custo_chamada(
            **argumentos
        )

    def converter_metricas(self, **alteracoes):

        argumentos = {
            "metricas": self.metricas,
            "cotacao": self.cotacao,
        }

        argumentos.update(alteracoes)

        return cm.converter_metricas_custos(
            **argumentos
        )

    def test_cria_cotacao_valida(self):

        self.assertEqual(
            self.cotacao.valor,
            Decimal("5.50"),
        )

        self.assertEqual(
            self.cotacao.moeda_origem,
            "USD",
        )

        self.assertEqual(
            self.cotacao.moeda_destino,
            "BRL",
        )

    def test_normaliza_cotacao_string(self):

        cotacao = replace(
            self.cotacao,
            valor="5.50",
        )

        self.assertEqual(
            cotacao.valor,
            Decimal("5.50"),
        )

    def test_normaliza_cotacao_inteira(self):

        cotacao = replace(
            self.cotacao,
            valor=5,
        )

        self.assertEqual(
            cotacao.valor,
            Decimal("5"),
        )

    def test_rejeita_cotacao_zero(self):

        with self.assertRaises(
            cm.ErroConversaoMonetariaIA
        ):

            replace(
                self.cotacao,
                valor=Decimal("0"),
            )

    def test_rejeita_cotacoes_invalidas(self):

        valores = (
            "-5.50",
            "NaN",
            "Infinity",
            "-Infinity",
            "abc",
            "",
            None,
            True,
            5.50,
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(ValueError):

                    replace(
                        self.cotacao,
                        valor=valor,
                    )

    def test_preserva_precisao_cotacao(self):

        cotacao = replace(
            self.cotacao,
            valor="5.123456789123456789",
        )

        self.assertEqual(
            cotacao.valor,
            Decimal("5.123456789123456789"),
        )

    def test_normaliza_moedas(self):

        cotacao = replace(
            self.cotacao,
            moeda_origem=" usd ",
            moeda_destino=" brl ",
        )

        self.assertEqual(
            cotacao.moeda_origem,
            "USD",
        )

        self.assertEqual(
            cotacao.moeda_destino,
            "BRL",
        )

    def test_rejeita_moedas_incompativeis(self):

        alteracoes = (
            {"moeda_origem": "EUR"},
            {"moeda_destino": "USD"},
            {"moeda_origem": "BRL"},
        )

        for alteracao in alteracoes:

            with self.subTest(alteracao=alteracao):

                with self.assertRaises(
                    cm.ErroConversaoMonetariaIA
                ):

                    replace(
                        self.cotacao,
                        **alteracao,
                    )

    def test_rejeita_datas_invalidas(self):

        for valor in (
            None,
            "2026-11-27",
            20261127,
            datetime(2026, 11, 27),
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(ValueError):

                    replace(
                        self.cotacao,
                        data_referencia=valor,
                    )

    def test_normaliza_fonte(self):

        cotacao = replace(
            self.cotacao,
            fonte="  Fonte de teste  ",
        )

        self.assertEqual(
            cotacao.fonte,
            "Fonte de teste",
        )

    def test_rejeita_fontes_invalidas(self):

        for valor in (
            "",
            "   ",
            None,
            123,
            "a" * 501,
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(ValueError):

                    replace(
                        self.cotacao,
                        fonte=valor,
                    )

    def test_valida_objeto_cotacao(self):

        self.assertIs(
            cm.validar_cotacao(self.cotacao),
            self.cotacao,
        )

    def test_rejeita_objeto_cotacao_invalido(self):

        with self.assertRaises(
            cm.ErroConversaoMonetariaIA
        ):

            cm.validar_cotacao(object())

    def test_converte_um_dolar(self):

        resultado = cm.converter_usd_para_brl(
            Decimal("1"),
            self.cotacao,
        )

        self.assertEqual(
            resultado,
            Decimal("5.50"),
        )

    def test_converte_cem_dolares(self):

        resultado = cm.converter_usd_para_brl(
            Decimal("100"),
            self.cotacao,
        )

        self.assertEqual(
            resultado,
            Decimal("550"),
        )

    def test_converte_zero(self):

        resultado = cm.converter_usd_para_brl(
            Decimal("0"),
            self.cotacao,
        )

        self.assertEqual(
            resultado,
            Decimal("0"),
        )

    def test_preserva_valor_indeterminado(self):

        self.assertIsNone(
            cm.converter_usd_para_brl(
                None,
                self.cotacao,
            )
        )

    def test_converte_valor_menor_que_centavo(self):

        resultado = cm.converter_usd_para_brl(
            Decimal("0.000915"),
            self.cotacao,
        )

        self.assertEqual(
            resultado,
            Decimal("0.0050325"),
        )

    def test_nao_arredonda_conversao_antecipadamente(self):

        resultado = cm.converter_usd_para_brl(
            Decimal("0.000001"),
            self.cotacao,
        )

        self.assertEqual(
            resultado,
            Decimal("0.0000055"),
        )

    def test_converte_valor_elevado(self):

        resultado = cm.converter_usd_para_brl(
            Decimal("1000000000000"),
            self.cotacao,
        )

        self.assertEqual(
            resultado,
            Decimal("5500000000000"),
        )

    def test_converte_com_precisao_decimal(self):

        valor = Decimal(
            "12345678901234567890.123456789"
        )

        cotacao = replace(
            self.cotacao,
            valor=Decimal("5.123456789"),
        )

        with localcontext() as contexto:

            contexto.prec = 80

            esperado = valor * cotacao.valor

        self.assertEqual(
            cm.converter_usd_para_brl(
                valor,
                cotacao,
            ),
            esperado,
        )

    def test_rejeita_valores_usd_invalidos(self):

        valores = (
            Decimal("-1"),
            Decimal("NaN"),
            Decimal("Infinity"),
            True,
            1.5,
            "abc",
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(ValueError):

                    cm.converter_usd_para_brl(
                        valor,
                        self.cotacao,
                    )

    def test_arredonda_centavos_para_cima(self):

        resultado = cm.arredondar_para_centavos(
            Decimal("1.005")
        )

        self.assertEqual(
            resultado,
            Decimal("1.01"),
        )

    def test_arredonda_centavos_para_baixo(self):

        resultado = cm.arredondar_para_centavos(
            Decimal("1.004")
        )

        self.assertEqual(
            resultado,
            Decimal("1.00"),
        )

    def test_arredonda_valor_zero(self):

        resultado = cm.arredondar_para_centavos(
            Decimal("0")
        )

        self.assertEqual(
            resultado,
            Decimal("0.00"),
        )

    def test_arredondamento_preserva_none(self):

        self.assertIsNone(
            cm.arredondar_para_centavos(None)
        )

    def test_formatacao_brasileira(self):

        resultado = cm.formatar_valor_brl(
            Decimal("1234.56")
        )

        self.assertEqual(
            resultado,
            "R$ 1.234,56",
        )

    def test_formatacao_zero(self):

        resultado = cm.formatar_valor_brl(
            Decimal("0")
        )

        self.assertEqual(
            resultado,
            "R$ 0,00",
        )

    def test_formatacao_indeterminada(self):

        self.assertEqual(
            cm.formatar_valor_brl(None),
            "Indeterminado",
        )

    def test_formatacao_oito_casas_decimais(self):

        resultado = cm.formatar_valor_brl(
            Decimal("0.0050325"),
            casas_decimais=8,
        )

        self.assertEqual(
            resultado,
            "R$ 0,00503250",
        )

    def test_formatacao_doze_casas_decimais(self):

        resultado = cm.formatar_valor_brl(
            Decimal("0.000000123456"),
            casas_decimais=12,
        )

        self.assertEqual(
            resultado,
            "R$ 0,000000123456",
        )

    def test_formatacao_sem_casas_decimais(self):

        resultado = cm.formatar_valor_brl(
            Decimal("1234.50"),
            casas_decimais=0,
        )

        self.assertEqual(
            resultado,
            "R$ 1.235",
        )

    def test_rejeita_casas_decimais_invalidas(self):

        for valor in (
            -1,
            13,
            True,
            2.5,
            "2",
            None,
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    cm.ErroConversaoMonetariaIA
                ):

                    cm.formatar_valor_brl(
                        Decimal("10"),
                        casas_decimais=valor,
                    )

    def test_converte_custo_individual(self):

        resultado = self.converter_chamada()

        self.assertEqual(
            resultado.custo_total_brl,
            Decimal("0.0050325"),
        )

        self.assertTrue(
            resultado.custo_determinado
        )

    def test_converte_custo_entrada(self):

        resultado = self.converter_chamada()

        self.assertEqual(
            resultado.custo_entrada_brl,
            Decimal("0.000825"),
        )

    def test_converte_custo_saida(self):

        resultado = self.converter_chamada()

        self.assertEqual(
            resultado.custo_saida_brl,
            Decimal("0.002750"),
        )

    def test_converte_custo_pensamento(self):

        resultado = self.converter_chamada()

        self.assertEqual(
            resultado.custo_pensamento_brl,
            Decimal("0.001375"),
        )

    def test_converte_custo_cache(self):

        resultado = self.converter_chamada()

        self.assertEqual(
            resultado.custo_cache_brl,
            Decimal("0.0000825"),
        )

    def test_componentes_coincidem_com_total_individual(self):

        resultado = self.converter_chamada()

        soma = (
            resultado.custo_entrada_brl
            + resultado.custo_saida_brl
            + resultado.custo_pensamento_brl
            + resultado.custo_cache_brl
        )

        self.assertEqual(
            soma,
            resultado.custo_total_brl,
        )

    def test_custo_individual_em_centavos(self):

        resultado = self.converter_chamada()

        self.assertEqual(
            resultado.custo_total_brl_centavos,
            Decimal("0.01"),
        )

        self.assertEqual(
            resultado.custo_total_brl,
            Decimal("0.0050325"),
        )

    def test_preserva_custo_original(self):

        resultado = self.converter_chamada()

        self.assertIs(
            resultado.custo_original,
            self.custo,
        )

    def test_preserva_cotacao_utilizada(self):

        resultado = self.converter_chamada()

        self.assertIs(
            resultado.cotacao,
            self.cotacao,
        )

    def test_preserva_chamada_indeterminada(self):

        custo = ci.calcular_custo_com_tarifa(
            consumo=mi.ConsumoTokens(),
            tarifa=self.tarifa,
            data_referencia=self.referencia,
        )

        resultado = self.converter_chamada(
            custo=custo
        )

        self.assertIsNone(
            resultado.custo_total_brl
        )

        self.assertFalse(
            resultado.custo_determinado
        )

        self.assertIsNone(
            resultado.custo_total_brl_centavos
        )

    def test_preserva_componentes_parcialmente_conhecidos(self):

        consumo = replace(
            self.consumo,
            tokens_cache=None,
        )

        custo = ci.calcular_custo_com_tarifa(
            consumo=consumo,
            tarifa=self.tarifa,
            data_referencia=self.referencia,
        )

        resultado = self.converter_chamada(
            custo=custo
        )

        self.assertIsNone(
            resultado.custo_total_brl
        )

        self.assertEqual(
            resultado.custo_saida_brl,
            Decimal("0.002750"),
        )

        self.assertIsNone(
            resultado.custo_cache_brl
        )

    def test_rejeita_custo_individual_invalido(self):

        with self.assertRaises(
            cm.ErroConversaoMonetariaIA
        ):

            self.converter_chamada(
                custo=object()
            )

    def test_converte_metricas_consolidadas(self):

        resultado = self.converter_metricas()

        self.assertEqual(
            resultado.custo_total_brl,
            Decimal("503.25"),
        )

        self.assertEqual(
            resultado.custo_conhecido_brl,
            Decimal("503.25"),
        )

    def test_converte_componentes_consolidados(self):

        resultado = self.converter_metricas()

        esperados = {
            "custo_entrada_brl": Decimal("82.50"),
            "custo_saida_brl": Decimal("275.00"),
            "custo_pensamento_brl": Decimal("137.50"),
            "custo_cache_brl": Decimal("8.25"),
        }

        for campo, esperado in esperados.items():

            with self.subTest(campo=campo):

                self.assertEqual(
                    getattr(resultado, campo),
                    esperado,
                )

    def test_converte_custo_medio_consolidado(self):

        resultado = self.converter_metricas()

        self.assertEqual(
            resultado.custo_medio_por_chamada_brl,
            Decimal("0.0050325"),
        )

    def test_preserva_cobertura_financeira(self):

        resultado = self.converter_metricas()

        self.assertEqual(
            resultado.cobertura_financeira,
            100.0,
        )

        self.assertTrue(
            resultado.custo_completo
        )

        self.assertEqual(
            resultado.situacao,
            "completo",
        )

    def test_preserva_metricas_parciais(self):

        metricas = replace(
            self.metricas,
            total_chamadas=200000,
            chamadas_sucesso=200000,
            chamadas_com_tarifa=200000,
            chamadas_custo_indeterminado=100000,
        )

        resultado = self.converter_metricas(
            metricas=metricas
        )

        self.assertEqual(
            resultado.custo_conhecido_brl,
            Decimal("503.25"),
        )

        self.assertIsNone(
            resultado.custo_total_brl
        )

        self.assertEqual(
            resultado.cobertura_financeira,
            50.0,
        )

        self.assertEqual(
            resultado.situacao,
            "parcial",
        )

        self.assertFalse(
            resultado.custo_completo
        )

    def test_preserva_metricas_sem_chamadas(self):

        metricas = mc.MetricasCustosIA(
            empresa_id="empresa-teste"
        )

        resultado = self.converter_metricas(
            metricas=metricas
        )

        self.assertEqual(
            resultado.custo_total_brl,
            Decimal("0"),
        )

        self.assertIsNone(
            resultado.custo_medio_por_chamada_brl
        )

        self.assertEqual(
            resultado.situacao,
            "sem_chamadas",
        )

    def test_preserva_metricas_totalmente_indeterminadas(self):

        metricas = mc.MetricasCustosIA(
            empresa_id="empresa-teste",
            total_chamadas=10,
            chamadas_custo_indeterminado=10,
        )

        resultado = self.converter_metricas(
            metricas=metricas
        )

        self.assertIsNone(
            resultado.custo_total_brl
        )

        self.assertIsNone(
            resultado.custo_medio_por_chamada_brl
        )

        self.assertEqual(
            resultado.situacao,
            "indeterminado",
        )

    def test_rejeita_metricas_invalidas(self):

        with self.assertRaises(
            cm.ErroConversaoMonetariaIA
        ):

            self.converter_metricas(
                metricas=object()
            )

    def test_metricas_em_centavos(self):

        resultado = self.converter_metricas()

        self.assertEqual(
            resultado.custo_conhecido_brl_centavos,
            Decimal("503.25"),
        )

        self.assertEqual(
            resultado.custo_total_brl_centavos,
            Decimal("503.25"),
        )

    def test_cotacao_para_dicionario(self):

        dados = cm.cotacao_para_dicionario(
            self.cotacao
        )

        self.assertEqual(
            dados["valor"],
            "5.50",
        )

        self.assertEqual(
            dados["data_referencia"],
            "2026-11-27",
        )

        self.assertEqual(
            dados["fonte"],
            "Cotação fictícia de teste",
        )

        self.assertEqual(
            dados["moeda_origem"],
            "USD",
        )

        self.assertEqual(
            dados["moeda_destino"],
            "BRL",
        )

    def test_custo_convertido_para_dicionario(self):

        resultado = self.converter_chamada()

        dados = cm.custo_convertido_para_dicionario(
            resultado
        )

        self.assertEqual(
            dados["moeda"],
            "BRL",
        )

        self.assertEqual(
            Decimal(dados["custo_total_brl"]),
            Decimal("0.0050325"),
        )

        self.assertEqual(
            dados["custo_total_formatado"],
            "R$ 0,00503250",
        )

        self.assertEqual(
            dados["cotacao"]["valor"],
            "5.50",
        )

    def test_metricas_convertidas_para_dicionario(self):

        resultado = self.converter_metricas()

        dados = (
            cm.metricas_convertidas_para_dicionario(
                resultado
            )
        )

        self.assertEqual(
            dados["empresa_id"],
            "empresa-teste",
        )

        self.assertEqual(
            dados["custo_total_formatado"],
            "R$ 503,25",
        )

        self.assertEqual(
            dados["cobertura_financeira"],
            100.0,
        )

        self.assertFalse(
            dados["simulacao_tarifaria"]
        )

    def test_dicionario_preserva_simulacao_tarifaria(self):

        metricas = replace(
            self.metricas,
            data_referencia_tarifas=self.referencia,
        )

        resultado = self.converter_metricas(
            metricas=metricas
        )

        dados = (
            cm.metricas_convertidas_para_dicionario(
                resultado
            )
        )

        self.assertTrue(
            dados["simulacao_tarifaria"]
        )

        self.assertEqual(
            dados["data_referencia_tarifas"],
            "2026-11-27",
        )

    def test_serializacao_json_preserva_precisao(self):

        resultado = self.converter_chamada()

        dados = cm.custo_convertido_para_dicionario(
            resultado
        )

        recuperado = json.loads(
            json.dumps(dados)
        )

        self.assertEqual(
            Decimal(
                recuperado["custo_total_brl"]
            ),
            resultado.custo_total_brl,
        )

    def test_converte_primeira_consulta_simulada(self):

        consumo = mi.ConsumoTokens(
            tokens_entrada=779,
            tokens_saida=109,
            tokens_total=888,
            tokens_pensamento=0,
            tokens_cache=0,
        )

        chamada = mi.RegistroChamadaIA(
            modelo="gemini-3.5-flash-lite",
            sucesso=True,
            duracao_ms=2597.827,
            consumo=consumo,
        )

        custo = ci.calcular_custo_chamada(
            chamada=chamada,
            data_referencia=self.referencia,
        )

        resultado = self.converter_chamada(
            custo=custo
        )

        self.assertEqual(
            resultado.custo_total_brl,
            Decimal("0.00278410"),
        )

    def test_consolidacao_antes_do_arredondamento(self):

        resultado = self.converter_chamada()

        quantidade = 1000

        total_preciso = (
            resultado.custo_total_brl
            * quantidade
        )

        total_arredondado = (
            resultado.custo_total_brl_centavos
            * quantidade
        )

        self.assertEqual(
            cm.arredondar_para_centavos(
                total_preciso
            ),
            Decimal("5.03"),
        )

        self.assertEqual(
            total_arredondado,
            Decimal("10.00"),
        )

        self.assertNotEqual(
            total_preciso,
            total_arredondado,
        )


if __name__ == "__main__":
    unittest.main()