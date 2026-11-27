import unittest
from types import SimpleNamespace
from unittest.mock import patch

import monitoramento_ia as mi


class TestMonitoramentoIA(unittest.TestCase):

    def criar_resposta(
        self,
        entrada=1200,
        saida=300,
        total=1500,
        pensamento=0,
        cache=0,
    ):
        return SimpleNamespace(
            usage_metadata=SimpleNamespace(
                prompt_token_count=entrada,
                candidates_token_count=saida,
                total_token_count=total,
                thoughts_token_count=pensamento,
                cached_content_token_count=cache,
            )
        )

    def test_normaliza_tokens_validos(self):
        self.assertEqual(
            mi.normalizar_quantidade_tokens(1500),
            1500,
        )

    def test_preserva_zero_tokens(self):
        self.assertEqual(
            mi.normalizar_quantidade_tokens(0),
            0,
        )

    def test_tokens_ausentes(self):
        self.assertIsNone(
            mi.normalizar_quantidade_tokens(None)
        )

    def test_rejeita_tokens_invalidos(self):
        for valor in (
            -1,
            -100,
            True,
            False,
            10.5,
            "100",
            [],
        ):
            with self.subTest(valor=valor):
                self.assertIsNone(
                    mi.normalizar_quantidade_tokens(
                        valor
                    )
                )

    def test_extrai_campo_de_objeto(self):
        objeto = SimpleNamespace(
            quantidade=150
        )

        self.assertEqual(
            mi.extrair_campo(
                objeto,
                "quantidade",
            ),
            150,
        )

    def test_extrai_campo_de_dicionario(self):
        self.assertEqual(
            mi.extrair_campo(
                {"quantidade": 200},
                "quantidade",
            ),
            200,
        )

    def test_campo_inexistente(self):
        self.assertIsNone(
            mi.extrair_campo(
                SimpleNamespace(),
                "quantidade",
            )
        )

    def test_extrai_campo_de_objeto_nulo(self):
        self.assertIsNone(
            mi.extrair_campo(
                None,
                "quantidade",
            )
        )

    def test_extrai_consumo_completo(self):
        resposta = self.criar_resposta(
            entrada=2000,
            saida=300,
            total=2500,
            pensamento=200,
            cache=500,
        )

        consumo = mi.extrair_consumo_tokens(
            resposta
        )

        self.assertEqual(
            consumo.tokens_entrada,
            2000,
        )

        self.assertEqual(
            consumo.tokens_saida,
            300,
        )

        self.assertEqual(
            consumo.tokens_total,
            2500,
        )

        self.assertEqual(
            consumo.tokens_pensamento,
            200,
        )

        self.assertEqual(
            consumo.tokens_cache,
            500,
        )

        self.assertTrue(
            consumo.possui_metadados
        )

    def test_extrai_consumo_de_dicionario(self):
        resposta = {
            "usage_metadata": {
                "prompt_token_count": 1000,
                "candidates_token_count": 200,
                "total_token_count": 1200,
            }
        }

        consumo = mi.extrair_consumo_tokens(
            resposta
        )

        self.assertEqual(
            consumo.tokens_entrada,
            1000,
        )

        self.assertEqual(
            consumo.tokens_saida,
            200,
        )

        self.assertEqual(
            consumo.tokens_total,
            1200,
        )

    def test_resposta_sem_metadados(self):
        resposta = SimpleNamespace()

        consumo = mi.extrair_consumo_tokens(
            resposta
        )

        self.assertFalse(
            consumo.possui_metadados
        )

        self.assertIsNone(
            consumo.tokens_entrada
        )

        self.assertIsNone(
            consumo.tokens_saida
        )

        self.assertIsNone(
            consumo.tokens_total
        )

    def test_resposta_nula(self):
        consumo = mi.extrair_consumo_tokens(
            None
        )

        self.assertEqual(
            consumo,
            mi.ConsumoTokens(),
        )

    def test_metadados_parciais(self):
        resposta = SimpleNamespace(
            usage_metadata=SimpleNamespace(
                prompt_token_count=500
            )
        )

        consumo = mi.extrair_consumo_tokens(
            resposta
        )

        self.assertEqual(
            consumo.tokens_entrada,
            500,
        )

        self.assertIsNone(
            consumo.tokens_saida
        )

        self.assertIsNone(
            consumo.tokens_total
        )

        self.assertTrue(
            consumo.possui_metadados
        )

    def test_metadados_invalidos(self):
        resposta = self.criar_resposta(
            entrada=-100,
            saida="200",
            total=True,
            pensamento=None,
            cache=None,
        )

        consumo = mi.extrair_consumo_tokens(
            resposta
        )

        self.assertFalse(
            consumo.possui_metadados
        )

    def test_zero_e_metadado_valido(self):
        consumo = mi.ConsumoTokens(
            tokens_entrada=0
        )

        self.assertTrue(
            consumo.possui_metadados
        )

    def test_total_ausente_nao_e_inventado(self):
        resposta = self.criar_resposta(
            entrada=1000,
            saida=200,
            total=None,
        )

        consumo = mi.extrair_consumo_tokens(
            resposta
        )

        self.assertIsNone(
            consumo.tokens_total
        )

    def test_preserva_total_informado_pelo_provedor(self):
        resposta = self.criar_resposta(
            entrada=1000,
            saida=200,
            total=1500,
            pensamento=300,
        )

        consumo = mi.extrair_consumo_tokens(
            resposta
        )

        self.assertEqual(
            consumo.tokens_total,
            1500,
        )

    def test_iniciar_cronometro(self):
        with patch.object(
            mi,
            "perf_counter",
            return_value=100.0,
        ):
            self.assertEqual(
                mi.iniciar_cronometro(),
                100.0,
            )

    def test_calcula_duracao_ms(self):
        duracao = mi.calcular_duracao_ms(
            10.0,
            fim=11.5,
        )

        self.assertEqual(
            duracao,
            1500.0,
        )

    def test_calcula_duracao_zero(self):
        self.assertEqual(
            mi.calcular_duracao_ms(
                10.0,
                fim=10.0,
            ),
            0.0,
        )

    def test_arredonda_duracao_ms(self):
        resultado = mi.calcular_duracao_ms(
            0,
            fim=1.23456789,
        )

        self.assertEqual(
            resultado,
            1234.568,
        )

    def test_duracao_utiliza_cronometro_atual(self):
        with patch.object(
            mi,
            "perf_counter",
            return_value=12.5,
        ):
            resultado = mi.calcular_duracao_ms(
                10.0
            )

        self.assertEqual(
            resultado,
            2500.0,
        )

    def test_rejeita_tempo_final_anterior(self):
        with self.assertRaisesRegex(
            mi.ErroMonitoramentoIA,
            "anterior",
        ):
            mi.calcular_duracao_ms(
                10.0,
                fim=9.0,
            )

    def test_rejeita_tempos_invalidos(self):
        for valor in (
            float("inf"),
            float("-inf"),
            float("nan"),
            None,
            True,
            "10",
        ):
            with self.subTest(valor=valor):
                with self.assertRaises(
                    mi.ErroMonitoramentoIA
                ):
                    mi.calcular_duracao_ms(
                        valor,
                        fim=20.0,
                    )

    def test_valida_modelo(self):
        resultado = mi.validar_modelo_monitorado(
            "  gemini-modelo-teste  "
        )

        self.assertEqual(
            resultado,
            "gemini-modelo-teste",
        )

    def test_rejeita_modelo_invalido(self):
        for valor in (
            "",
            "   ",
            None,
            123,
        ):
            with self.subTest(valor=valor):
                with self.assertRaises(
                    mi.ErroMonitoramentoIA
                ):
                    mi.validar_modelo_monitorado(
                        valor
                    )

    def test_normaliza_codigo_erro(self):
        for codigo in (
            400,
            401,
            403,
            404,
            429,
            500,
            503,
        ):
            with self.subTest(codigo=codigo):
                self.assertEqual(
                    mi.normalizar_codigo_erro(
                        codigo
                    ),
                    codigo,
                )

    def test_rejeita_codigo_erro_invalido(self):
        for codigo in (
            None,
            True,
            99,
            600,
            -1,
            "429",
        ):
            with self.subTest(codigo=codigo):
                self.assertIsNone(
                    mi.normalizar_codigo_erro(
                        codigo
                    )
                )

    def test_cria_registro_de_sucesso(self):
        resposta = self.criar_resposta()

        registro = mi.criar_registro_sucesso(
            modelo="gemini-modelo-teste",
            resposta=resposta,
            inicio=10.0,
            fim=12.5,
        )

        self.assertTrue(
            registro.sucesso
        )

        self.assertEqual(
            registro.provedor,
            "gemini",
        )

        self.assertEqual(
            registro.modelo,
            "gemini-modelo-teste",
        )

        self.assertEqual(
            registro.duracao_ms,
            2500.0,
        )

        self.assertEqual(
            registro.duracao_segundos,
            2.5,
        )

        self.assertEqual(
            registro.consumo.tokens_total,
            1500,
        )

        self.assertIsNone(
            registro.tipo_erro
        )

    def test_registro_sucesso_sem_metadados(self):
        registro = mi.criar_registro_sucesso(
            modelo="gemini-modelo-teste",
            resposta=SimpleNamespace(),
            inicio=10.0,
            fim=11.0,
        )

        self.assertTrue(
            registro.sucesso
        )

        self.assertFalse(
            registro.consumo.possui_metadados
        )

    def test_cria_registro_de_erro(self):
        erro = RuntimeError(
            "Falha fictícia."
        )

        registro = mi.criar_registro_erro(
            modelo="gemini-modelo-teste",
            erro=erro,
            inicio=10.0,
            fim=13.0,
        )

        self.assertFalse(
            registro.sucesso
        )

        self.assertEqual(
            registro.tipo_erro,
            "RuntimeError",
        )

        self.assertEqual(
            registro.duracao_ms,
            3000.0,
        )

        self.assertFalse(
            registro.consumo.possui_metadados
        )

        self.assertIsNone(
            registro.codigo_erro
        )

    def test_registra_codigo_http_do_erro(self):

        class ErroAPITeste(Exception):
            code = 429

        registro = mi.criar_registro_erro(
            modelo="gemini-modelo-teste",
            erro=ErroAPITeste(
                "Limite atingido."
            ),
            inicio=10.0,
            fim=11.0,
        )

        self.assertEqual(
            registro.codigo_erro,
            429,
        )

        self.assertEqual(
            registro.tipo_erro,
            "ErroAPITeste",
        )

    def test_rejeita_objeto_de_erro_invalido(self):
        with self.assertRaisesRegex(
            mi.ErroMonitoramentoIA,
            "Objeto de erro inválido",
        ):
            mi.criar_registro_erro(
                modelo="gemini-modelo-teste",
                erro="erro",
                inicio=10.0,
                fim=11.0,
            )

    def test_registro_nao_armazena_mensagem_sensivel(self):
        mensagem_sensivel = (
            "CREDENCIAL_FICTICIA_DE_TESTE"
        )

        registro = mi.criar_registro_erro(
            modelo="gemini-modelo-teste",
            erro=RuntimeError(
                mensagem_sensivel
            ),
            inicio=10.0,
            fim=11.0,
        )

        dados = mi.registro_para_dicionario(
            registro
        )

        self.assertNotIn(
            mensagem_sensivel,
            str(dados),
        )

    def test_converte_consumo_para_dicionario(self):
        consumo = mi.ConsumoTokens(
            tokens_entrada=1000,
            tokens_saida=250,
            tokens_total=1250,
        )

        resultado = mi.consumo_para_dicionario(
            consumo
        )

        self.assertEqual(
            resultado["tokens_entrada"],
            1000,
        )

        self.assertEqual(
            resultado["tokens_saida"],
            250,
        )

        self.assertEqual(
            resultado["tokens_total"],
            1250,
        )

        self.assertTrue(
            resultado["possui_metadados"]
        )

    def test_dicionario_preserva_metadados_ausentes(self):
        resultado = mi.consumo_para_dicionario(
            mi.ConsumoTokens()
        )

        self.assertIsNone(
            resultado["tokens_entrada"]
        )

        self.assertIsNone(
            resultado["tokens_saida"]
        )

        self.assertIsNone(
            resultado["tokens_total"]
        )

        self.assertFalse(
            resultado["possui_metadados"]
        )

    def test_converte_registro_para_dicionario(self):
        registro = mi.criar_registro_sucesso(
            modelo="gemini-modelo-teste",
            resposta=self.criar_resposta(),
            inicio=10.0,
            fim=12.0,
        )

        resultado = mi.registro_para_dicionario(
            registro
        )

        self.assertEqual(
            resultado["provedor"],
            "gemini",
        )

        self.assertEqual(
            resultado["modelo"],
            "gemini-modelo-teste",
        )

        self.assertTrue(
            resultado["sucesso"]
        )

        self.assertEqual(
            resultado["duracao_ms"],
            2000.0,
        )

        self.assertEqual(
            resultado["duracao_segundos"],
            2.0,
        )

        self.assertEqual(
            resultado["consumo"]["tokens_total"],
            1500,
        )


if __name__ == "__main__":
    unittest.main()