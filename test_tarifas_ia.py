import unittest
import json

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import tarifas_ia as ti


class TestTarifasIA(unittest.TestCase):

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

    def localizar(self, **alteracoes):

        argumentos = {
            "provedor": "gemini",
            "modelo": "modelo-teste",
            "data_referencia": self.referencia,
            "tarifas": (self.tarifa,),
        }

        argumentos.update(alteracoes)

        return ti.localizar_tarifa(
            **argumentos
        )

    def test_normaliza_decimal(self):

        self.assertEqual(
            ti.normalizar_valor_monetario(
                Decimal("0.30")
            ),
            Decimal("0.30"),
        )

    def test_normaliza_string_monetaria(self):

        self.assertEqual(
            ti.normalizar_valor_monetario(
                "2.50"
            ),
            Decimal("2.50"),
        )

    def test_normaliza_inteiro(self):

        self.assertEqual(
            ti.normalizar_valor_monetario(5),
            Decimal("5"),
        )

    def test_permite_valor_zero(self):

        self.assertEqual(
            ti.normalizar_valor_monetario("0"),
            Decimal("0"),
        )

    def test_preserva_precisao_decimal(self):

        valor = "0.000000000123456789"

        resultado = (
            ti.normalizar_valor_monetario(
                valor
            )
        )

        self.assertEqual(
            resultado,
            Decimal(valor),
        )

    def test_rejeita_float(self):

        for valor in (
            0.30,
            2.50,
            0.0,
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    ti.normalizar_valor_monetario(
                        valor
                    )

    def test_rejeita_valores_monetarios_invalidos(self):

        valores = (
            None,
            True,
            False,
            "",
            "abc",
            "0,30",
            [],
            {},
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    ti.normalizar_valor_monetario(
                        valor
                    )

    def test_rejeita_valores_negativos(self):

        for valor in (
            "-0.30",
            -1,
            Decimal("-2.50"),
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    ti.normalizar_valor_monetario(
                        valor
                    )

    def test_rejeita_valores_nao_finitos(self):

        valores = (
            "NaN",
            "sNaN",
            "Infinity",
            "-Infinity",
            Decimal("NaN"),
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    ti.normalizar_valor_monetario(
                        valor
                    )

    def test_cria_tarifa_valida(self):

        self.assertEqual(
            self.tarifa.provedor,
            "gemini",
        )

        self.assertEqual(
            self.tarifa.modelo,
            "modelo-teste",
        )

        self.assertEqual(
            self.tarifa.moeda,
            "USD",
        )

        self.assertEqual(
            self.tarifa.plano,
            "pago",
        )

        self.assertEqual(
            self.tarifa.modalidade,
            "standard",
        )

    def test_normaliza_campos_textuais(self):

        tarifa = replace(
            self.tarifa,
            provedor=" GEMINI ",
            modelo=" modelo-teste ",
            modalidade=" STANDARD ",
            plano=" PAGO ",
            moeda=" usd ",
        )

        self.assertEqual(
            tarifa.provedor,
            "gemini",
        )

        self.assertEqual(
            tarifa.modelo,
            "modelo-teste",
        )

        self.assertEqual(
            tarifa.modalidade,
            "standard",
        )

        self.assertEqual(
            tarifa.plano,
            "pago",
        )

        self.assertEqual(
            tarifa.moeda,
            "USD",
        )

    def test_preserva_maiusculas_do_modelo(self):

        tarifa = replace(
            self.tarifa,
            modelo=" Modelo-Teste ",
        )

        self.assertEqual(
            tarifa.modelo,
            "Modelo-Teste",
        )

    def test_rejeita_campos_textuais_invalidos(self):

        campos = (
            "provedor",
            "modelo",
            "modalidade",
            "plano",
            "moeda",
            "fonte",
        )

        for campo in campos:

            for valor in (
                None,
                "",
                "   ",
                123,
            ):

                with self.subTest(
                    campo=campo,
                    valor=valor,
                ):

                    with self.assertRaises(
                        ti.ErroTarifasIA
                    ):

                        replace(
                            self.tarifa,
                            **{campo: valor},
                        )

    def test_rejeita_textos_acima_do_limite(self):

        limites = {
            "provedor": 40,
            "modelo": 160,
            "modalidade": 40,
            "plano": 40,
            "moeda": 10,
            "fonte": 1000,
        }

        for campo, limite in limites.items():

            with self.subTest(campo=campo):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    replace(
                        self.tarifa,
                        **{
                            campo: "a" * (limite + 1)
                        },
                    )

    def test_rejeita_moeda_diferente_de_usd(self):

        for moeda in (
            "BRL",
            "EUR",
            "GBP",
        ):

            with self.subTest(moeda=moeda):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    replace(
                        self.tarifa,
                        moeda=moeda,
                    )

    def test_normaliza_precos_da_tarifa(self):

        tarifa = replace(
            self.tarifa,
            preco_entrada="0.30",
            preco_saida="2.50",
            preco_pensamento=2,
            preco_cache="0.03",
        )

        self.assertIsInstance(
            tarifa.preco_entrada,
            Decimal,
        )

        self.assertIsInstance(
            tarifa.preco_saida,
            Decimal,
        )

        self.assertIsInstance(
            tarifa.preco_pensamento,
            Decimal,
        )

        self.assertIsInstance(
            tarifa.preco_cache,
            Decimal,
        )

    def test_rejeita_precos_invalidos_na_tarifa(self):

        campos = (
            "preco_entrada",
            "preco_saida",
            "preco_pensamento",
            "preco_cache",
        )

        for campo in campos:

            with self.subTest(campo=campo):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    replace(
                        self.tarifa,
                        **{campo: "-1"},
                    )

    def test_permite_tarifa_cache_ausente(self):

        tarifa = replace(
            self.tarifa,
            preco_cache=None,
        )

        self.assertIsNone(
            tarifa.preco_cache
        )

        self.assertFalse(
            tarifa.possui_tarifa_cache
        )

    def test_cache_gratuito_e_tarifa_conhecida(self):

        tarifa = replace(
            self.tarifa,
            preco_cache=Decimal("0"),
        )

        self.assertTrue(
            tarifa.possui_tarifa_cache
        )

        self.assertEqual(
            tarifa.preco_cache,
            Decimal("0"),
        )

    def test_rejeita_precos_obrigatorios_ausentes(self):

        for campo in (
            "preco_entrada",
            "preco_saida",
            "preco_pensamento",
        ):

            with self.subTest(campo=campo):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    replace(
                        self.tarifa,
                        **{campo: None},
                    )

    def test_rejeita_configuracoes_nao_booleanas(self):

        campos = (
            "cache_incluido_na_entrada",
            "pensamento_incluido_na_saida",
        )

        for campo in campos:

            for valor in (
                1,
                0,
                None,
                "True",
            ):

                with self.subTest(
                    campo=campo,
                    valor=valor,
                ):

                    with self.assertRaises(
                        ti.ErroTarifasIA
                    ):

                        replace(
                            self.tarifa,
                            **{campo: valor},
                        )

    def test_rejeita_datas_invalidas(self):

        for valor in (
            None,
            "2026-11-27",
            20261127,
            datetime(2026, 11, 27),
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    ti.validar_data_tarifa(
                        valor,
                        "referência",
                    )

    def test_rejeita_vigencia_final_anterior(self):

        with self.assertRaises(
            ti.ErroTarifasIA
        ):

            replace(
                self.tarifa,
                vigencia_fim=date(
                    2026, 10, 31
                ),
            )

    def test_rejeita_vigencia_final_igual_ao_inicio(self):

        with self.assertRaises(
            ti.ErroTarifasIA
        ):

            replace(
                self.tarifa,
                vigencia_fim=(
                    self.tarifa.vigencia_inicio
                ),
            )

    def test_vigencia_inicio_inclusivo(self):

        self.assertTrue(
            self.tarifa.vigente_em(
                date(2026, 11, 1)
            )
        )

    def test_vigencia_final_exclusivo(self):

        tarifa = replace(
            self.tarifa,
            vigencia_fim=date(
                2026, 12, 1
            ),
        )

        self.assertTrue(
            tarifa.vigente_em(
                date(2026, 11, 30)
            )
        )

        self.assertFalse(
            tarifa.vigente_em(
                date(2026, 12, 1)
            )
        )

    def test_nao_vigente_antes_do_inicio(self):

        self.assertFalse(
            self.tarifa.vigente_em(
                date(2026, 10, 31)
            )
        )

    def test_vigencia_sem_data_final(self):

        self.assertTrue(
            self.tarifa.vigente_em(
                date(2030, 1, 1)
            )
        )

    def test_identifica_chave_da_tarifa(self):

        self.assertEqual(
            ti.chave_tarifa(self.tarifa),
            (
                "gemini",
                "modelo-teste",
                "standard",
                "pago",
            ),
        )

    def test_identifica_tarifas_sobrepostas(self):

        segunda = replace(
            self.tarifa,
            vigencia_inicio=date(
                2026, 11, 15
            ),
        )

        self.assertTrue(
            ti.tarifas_sobrepostas(
                self.tarifa,
                segunda,
            )
        )

    def test_permite_vigencias_consecutivas(self):

        primeira = replace(
            self.tarifa,
            vigencia_fim=date(
                2026, 12, 1
            ),
        )

        segunda = replace(
            self.tarifa,
            vigencia_inicio=date(
                2026, 12, 1
            ),
        )

        self.assertFalse(
            ti.tarifas_sobrepostas(
                primeira,
                segunda,
            )
        )

        resultado = ti.validar_catalogo_tarifas(
            (primeira, segunda)
        )

        self.assertEqual(
            len(resultado),
            2,
        )

    def test_permite_intervalos_sem_tarifa(self):

        primeira = replace(
            self.tarifa,
            vigencia_fim=date(
                2026, 11, 15
            ),
        )

        segunda = replace(
            self.tarifa,
            vigencia_inicio=date(
                2026, 12, 1
            ),
        )

        self.assertFalse(
            ti.tarifas_sobrepostas(
                primeira,
                segunda,
            )
        )

        resultado = self.localizar(
            tarifas=(primeira, segunda)
        )

        self.assertIsNone(resultado)

    def test_modelos_diferentes_nao_sobrepoem(self):

        segunda = replace(
            self.tarifa,
            modelo="outro-modelo",
        )

        self.assertFalse(
            ti.tarifas_sobrepostas(
                self.tarifa,
                segunda,
            )
        )

    def test_provedores_diferentes_nao_sobrepoem(self):

        segunda = replace(
            self.tarifa,
            provedor="outro-provedor",
        )

        self.assertFalse(
            ti.tarifas_sobrepostas(
                self.tarifa,
                segunda,
            )
        )

    def test_modalidades_diferentes_nao_sobrepoem(self):

        segunda = replace(
            self.tarifa,
            modalidade="batch",
        )

        self.assertFalse(
            ti.tarifas_sobrepostas(
                self.tarifa,
                segunda,
            )
        )

    def test_planos_diferentes_nao_sobrepoem(self):

        segunda = replace(
            self.tarifa,
            plano="gratuito",
        )

        self.assertFalse(
            ti.tarifas_sobrepostas(
                self.tarifa,
                segunda,
            )
        )

    def test_rejeita_catalogo_com_sobreposicao(self):

        segunda = replace(
            self.tarifa,
            vigencia_inicio=date(
                2026, 11, 15
            ),
        )

        with self.assertRaisesRegex(
            ti.ErroTarifasIA,
            "sobrepostos",
        ):

            ti.validar_catalogo_tarifas(
                (
                    self.tarifa,
                    segunda,
                )
            )

    def test_rejeita_tarifa_duplicada(self):

        with self.assertRaises(
            ti.ErroTarifasIA
        ):

            ti.validar_catalogo_tarifas(
                (
                    self.tarifa,
                    self.tarifa,
                )
            )

    def test_rejeita_catalogo_invalido(self):

        valores = (
            None,
            123,
            "catalogo",
            (object(),),
            (self.tarifa, None),
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    ti.validar_catalogo_tarifas(
                        valor
                    )

    def test_permite_catalogo_vazio(self):

        self.assertEqual(
            ti.validar_catalogo_tarifas(()),
            (),
        )

        self.assertIsNone(
            self.localizar(tarifas=())
        )

    def test_localiza_tarifa_vigente(self):

        resultado = self.localizar()

        self.assertEqual(
            resultado,
            self.tarifa,
        )

    def test_modelo_desconhecido_retorna_none(self):

        self.assertIsNone(
            self.localizar(
                modelo="modelo-inexistente"
            )
        )

    def test_provedor_desconhecido_retorna_none(self):

        self.assertIsNone(
            self.localizar(
                provedor="outro-provedor"
            )
        )

    def test_modalidade_desconhecida_retorna_none(self):

        self.assertIsNone(
            self.localizar(
                modalidade="batch"
            )
        )

    def test_plano_desconhecido_retorna_none(self):

        self.assertIsNone(
            self.localizar(
                plano="gratuito"
            )
        )

    def test_localiza_tarifa_com_textos_normalizados(self):

        resultado = self.localizar(
            provedor=" GEMINI ",
            modelo=" modelo-teste ",
            modalidade=" STANDARD ",
            plano=" PAGO ",
        )

        self.assertEqual(
            resultado,
            self.tarifa,
        )

    def test_nao_utiliza_preco_de_outro_modelo(self):

        outra = replace(
            self.tarifa,
            modelo="modelo-b",
            preco_entrada=Decimal("1.00"),
        )

        resultado = self.localizar(
            modelo="modelo-c",
            tarifas=(
                self.tarifa,
                outra,
            ),
        )

        self.assertIsNone(resultado)

    def test_localiza_tarifa_historica_correta(self):

        anterior = replace(
            self.tarifa,
            preco_entrada=Decimal("0.20"),
            vigencia_inicio=date(
                2026, 10, 1
            ),
            vigencia_fim=date(
                2026, 11, 1
            ),
        )

        catalogo = (
            anterior,
            self.tarifa,
        )

        resultado = self.localizar(
            data_referencia=date(
                2026, 10, 15
            ),
            tarifas=catalogo,
        )

        self.assertEqual(
            resultado.preco_entrada,
            Decimal("0.20"),
        )

    def test_localiza_tarifa_na_data_de_transicao(self):

        anterior = replace(
            self.tarifa,
            preco_entrada=Decimal("0.20"),
            vigencia_inicio=date(
                2026, 10, 1
            ),
            vigencia_fim=date(
                2026, 11, 1
            ),
        )

        resultado = self.localizar(
            data_referencia=date(
                2026, 11, 1
            ),
            tarifas=(
                anterior,
                self.tarifa,
            ),
        )

        self.assertEqual(
            resultado.preco_entrada,
            Decimal("0.30"),
        )

    def test_rejeita_filtros_invalidos(self):

        filtros = (
            {"provedor": ""},
            {"modelo": ""},
            {"modalidade": ""},
            {"plano": ""},
            {"data_referencia": "2026-11-27"},
        )

        for filtro in filtros:

            with self.subTest(filtro=filtro):

                with self.assertRaises(
                    ti.ErroTarifasIA
                ):

                    self.localizar(
                        **filtro
                    )

    def test_listagem_por_provedor(self):

        outra = replace(
            self.tarifa,
            provedor="outro-provedor",
        )

        resultado = ti.listar_tarifas(
            provedor=" GEMINI ",
            tarifas=(
                self.tarifa,
                outra,
            ),
        )

        self.assertEqual(
            resultado,
            (self.tarifa,),
        )

    def test_listagem_por_modelo(self):

        outra = replace(
            self.tarifa,
            modelo="modelo-b",
        )

        resultado = ti.listar_tarifas(
            modelo="modelo-b",
            tarifas=(
                self.tarifa,
                outra,
            ),
        )

        self.assertEqual(
            resultado,
            (outra,),
        )

    def test_listagem_por_data(self):

        futura = replace(
            self.tarifa,
            modelo="modelo-futuro",
            vigencia_inicio=date(
                2027, 1, 1
            ),
        )

        resultado = ti.listar_tarifas(
            data_referencia=self.referencia,
            tarifas=(
                self.tarifa,
                futura,
            ),
        )

        self.assertEqual(
            resultado,
            (self.tarifa,),
        )

    def test_listagem_ordenada(self):

        primeira = replace(
            self.tarifa,
            modelo="modelo-a",
        )

        segunda = replace(
            self.tarifa,
            modelo="modelo-b",
        )

        resultado = ti.listar_tarifas(
            tarifas=(
                segunda,
                primeira,
            )
        )

        self.assertEqual(
            resultado,
            (
                primeira,
                segunda,
            ),
        )

    def test_listagem_sem_resultados(self):

        resultado = ti.listar_tarifas(
            modelo="modelo-inexistente",
            tarifas=(self.tarifa,),
        )

        self.assertEqual(
            resultado,
            (),
        )

    def test_catalogo_padrao_valido(self):

        resultado = ti.validar_catalogo_tarifas(
            ti.TARIFAS_PADRAO
        )

        self.assertGreaterEqual(
            len(resultado),
            1,
        )

    def test_tarifa_padrao_gemini(self):

        tarifa = ti.localizar_tarifa(
            provedor="gemini",
            modelo="gemini-3.5-flash-lite",
            data_referencia=date(
                2026, 11, 27
            ),
        )

        self.assertIsNotNone(tarifa)

        self.assertEqual(
            tarifa.preco_entrada,
            Decimal("0.30"),
        )

        self.assertEqual(
            tarifa.preco_saida,
            Decimal("2.50"),
        )

        self.assertEqual(
            tarifa.preco_pensamento,
            Decimal("2.50"),
        )

        self.assertEqual(
            tarifa.preco_cache,
            Decimal("0.03"),
        )

        self.assertEqual(
            tarifa.fonte,
            ti.FONTE_OFICIAL_GEMINI,
        )

    def test_tarifa_padrao_nao_e_retroativa(self):

        tarifa = ti.localizar_tarifa(
            provedor="gemini",
            modelo="gemini-3.5-flash-lite",
            data_referencia=date(
                2026, 11, 26
            ),
        )

        self.assertIsNone(tarifa)

    def test_configuracao_cache_e_pensamento(self):

        self.assertTrue(
            self.tarifa.cache_incluido_na_entrada
        )

        self.assertFalse(
            self.tarifa.pensamento_incluido_na_saida
        )

    def test_tarifa_para_dicionario(self):

        dados = ti.tarifa_para_dicionario(
            self.tarifa
        )

        self.assertEqual(
            dados["preco_entrada"],
            "0.30",
        )

        self.assertEqual(
            dados["preco_saida"],
            "2.50",
        )

        self.assertEqual(
            dados["preco_cache"],
            "0.03",
        )

        self.assertEqual(
            dados["moeda"],
            "USD",
        )

        self.assertEqual(
            dados["tokens_por_unidade"],
            1000000,
        )

        self.assertEqual(
            dados["vigencia_inicio"],
            "2026-11-01",
        )

        self.assertIsNone(
            dados["vigencia_fim"]
        )

    def test_dicionario_preserva_cache_desconhecido(self):

        tarifa = replace(
            self.tarifa,
            preco_cache=None,
        )

        dados = ti.tarifa_para_dicionario(
            tarifa
        )

        self.assertIsNone(
            dados["preco_cache"]
        )

        self.assertFalse(
            dados["possui_tarifa_cache"]
        )

    def test_serializacao_json_preserva_precisao(self):

        tarifa = replace(
            self.tarifa,
            preco_entrada=Decimal(
                "0.000000000123456789"
            ),
        )

        dados = ti.tarifa_para_dicionario(
            tarifa
        )

        serializado = json.dumps(dados)

        recuperado = json.loads(serializado)

        self.assertEqual(
            Decimal(
                recuperado["preco_entrada"]
            ),
            tarifa.preco_entrada,
        )

    def test_conversao_para_tabela(self):

        outra = replace(
            self.tarifa,
            modelo="modelo-b",
        )

        resultado = ti.tarifas_para_tabela(
            (
                self.tarifa,
                outra,
            )
        )

        self.assertEqual(
            len(resultado),
            2,
        )

        self.assertEqual(
            resultado[0]["modelo"],
            "modelo-teste",
        )

        self.assertEqual(
            resultado[1]["modelo"],
            "modelo-b",
        )

    def test_conversao_tabela_vazia(self):

        self.assertEqual(
            ti.tarifas_para_tabela(()),
            [],
        )


if __name__ == "__main__":
    unittest.main()