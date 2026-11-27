import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from google.genai import types

import consulta_ia as ci
import monitoramento_ia as mi


class TestConsultaIAMonitoramento(unittest.TestCase):

    def setUp(self):
        self.pergunta = "Como realizar a limpeza?"

        self.chave = "chave-ficticia"
        self.modelo = "gemini-modelo-teste"

        documentos = [
            (
                Path("POP-001.txt"),
                "O equipamento deve ser desligado "
                "antes da limpeza.",
            )
        ]

        resultados = ci.buscar_por_pergunta(
            documentos,
            self.pergunta,
        )

        self.assertTrue(
            resultados,
            "A busca precisa retornar resultados "
            "para preparar o pacote de teste.",
        )

        self.pacote = ci.preparar_pacote(
            resultados
        )

        self.registros = []

        self.resposta = SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    finish_reason=types.FinishReason.STOP
                )
            ],
            text='{"status": "sem_evidencia", "itens": []}',
            usage_metadata=SimpleNamespace(
                prompt_token_count=1000,
                candidates_token_count=200,
                total_token_count=1300,
                thoughts_token_count=100,
                cached_content_token_count=0,
            ),
        )

    def configurar_cliente(self, cliente_mock):
        cliente = (
            cliente_mock.return_value
            .__enter__.return_value
        )

        gerar = cliente.models.generate_content

        gerar.return_value = self.resposta

        return gerar

    def executar_consulta(self, callback=True):
        argumentos = {}

        if callback:
            argumentos["ao_registrar_chamada"] = (
                self.registros.append
            )

        return ci.gerar_resposta(
            self.pergunta,
            self.pacote,
            self.chave,
            self.modelo,
            **argumentos,
        )

    def test_registra_chamada_com_sucesso(self):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            gerar = self.configurar_cliente(
                cliente
            )

            self.executar_consulta()

        gerar.assert_called_once()

        self.assertEqual(
            len(self.registros),
            1,
        )

        registro = self.registros[0]

        self.assertIsInstance(
            registro,
            mi.RegistroChamadaIA,
        )

        self.assertTrue(registro.sucesso)

        self.assertEqual(
            registro.provedor,
            "gemini",
        )

        self.assertEqual(
            registro.modelo,
            self.modelo,
        )

    def test_captura_tokens_reais_do_provedor(self):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            self.executar_consulta()

        consumo = self.registros[0].consumo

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
            1300,
        )

        self.assertEqual(
            consumo.tokens_pensamento,
            100,
        )

        self.assertEqual(
            consumo.tokens_cache,
            0,
        )

    def test_captura_duracao_da_chamada(self):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            with patch.object(
                mi,
                "iniciar_cronometro",
                side_effect=[10.0, 12.5],
            ):

                self.executar_consulta()

        registro = self.registros[0]

        self.assertEqual(
            registro.duracao_ms,
            2500.0,
        )

        self.assertEqual(
            registro.duracao_segundos,
            2.5,
        )

    def test_chamada_sem_callback_continua_funcionando(
        self,
    ):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            gerar = self.configurar_cliente(
                cliente
            )

            resultado = self.executar_consulta(
                callback=False
            )

        gerar.assert_called_once()

        self.assertEqual(
            resultado.status,
            "sem_evidencia",
        )

        self.assertEqual(
            self.registros,
            [],
        )

    def test_callback_nao_modifica_resposta(self):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            resultado_sem_callback = (
                self.executar_consulta(
                    callback=False
                )
            )

            resultado_com_callback = (
                self.executar_consulta(
                    callback=True
                )
            )

        self.assertEqual(
            resultado_sem_callback,
            resultado_com_callback,
        )

    def test_registra_erro_da_chamada(self):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            gerar = self.configurar_cliente(
                cliente
            )

            gerar.side_effect = RuntimeError(
                "Falha fictícia da API."
            )

            with self.assertRaises(RuntimeError):
                self.executar_consulta()

        self.assertEqual(
            len(self.registros),
            1,
        )

        registro = self.registros[0]

        self.assertFalse(registro.sucesso)

        self.assertEqual(
            registro.tipo_erro,
            "RuntimeError",
        )

        self.assertFalse(
            registro.consumo.possui_metadados
        )

    def test_preserva_codigo_http_do_erro(self):

        class ErroAPITeste(Exception):
            code = 429

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            gerar = self.configurar_cliente(
                cliente
            )

            gerar.side_effect = ErroAPITeste(
                "Limite atingido."
            )

            with self.assertRaises(ErroAPITeste):
                self.executar_consulta()

        registro = self.registros[0]

        self.assertEqual(
            registro.codigo_erro,
            429,
        )

        self.assertFalse(registro.sucesso)

    def test_mensagem_sensivel_nao_entra_no_monitoramento(
        self,
    ):
        mensagem = (
            "CREDENCIAL_FICTICIA_CONFIDENCIAL"
        )

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            gerar = self.configurar_cliente(
                cliente
            )

            gerar.side_effect = RuntimeError(
                mensagem
            )

            with self.assertRaises(RuntimeError):
                self.executar_consulta()

        registro = mi.registro_para_dicionario(
            self.registros[0]
        )

        self.assertNotIn(
            mensagem,
            str(registro),
        )

    def test_resposta_sem_metadados(self):
        self.resposta.usage_metadata = None

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            self.executar_consulta()

        registro = self.registros[0]

        self.assertTrue(registro.sucesso)

        self.assertFalse(
            registro.consumo.possui_metadados
        )

        self.assertIsNone(
            registro.consumo.tokens_total
        )

    def test_resposta_sem_candidatos_registra_consumo(
        self,
    ):
        self.resposta.candidates = []

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            with self.assertRaisesRegex(
                ValueError,
                "resposta utilizável",
            ):
                self.executar_consulta()

        self.assertEqual(
            len(self.registros),
            1,
        )

        registro = self.registros[0]

        self.assertTrue(registro.sucesso)

        self.assertEqual(
            registro.consumo.tokens_total,
            1300,
        )

    def test_resposta_interrompida_registra_consumo(
        self,
    ):
        self.resposta.candidates = [
            SimpleNamespace(
                finish_reason=(
                    types.FinishReason.MAX_TOKENS
                )
            )
        ]

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            with self.assertRaisesRegex(
                ValueError,
                "interrompida ou bloqueada",
            ):
                self.executar_consulta()

        self.assertEqual(
            len(self.registros),
            1,
        )

        self.assertEqual(
            self.registros[0].consumo.tokens_total,
            1300,
        )

    def test_resposta_sem_texto_registra_consumo(
        self,
    ):
        self.resposta.text = ""

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            with self.assertRaisesRegex(
                ValueError,
                "resposta sem texto",
            ):
                self.executar_consulta()

        self.assertEqual(
            len(self.registros),
            1,
        )

        self.assertTrue(
            self.registros[0].sucesso
        )

    def test_rejeicao_na_validacao_preserva_monitoramento(
        self,
    ):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            with patch.object(
                ci,
                "validar_resposta",
                side_effect=ValueError(
                    "Resposta rejeitada."
                ),
            ):

                with self.assertRaisesRegex(
                    ValueError,
                    "Resposta rejeitada",
                ):
                    self.executar_consulta()

        self.assertEqual(
            len(self.registros),
            1,
        )

        self.assertEqual(
            self.registros[0].consumo.tokens_total,
            1300,
        )

    def test_pergunta_vazia_nao_gera_monitoramento(
        self,
    ):
        self.pergunta = "   "

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            with self.assertRaises(ValueError):
                self.executar_consulta()

        cliente.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_pacote_invalido_nao_gera_monitoramento(
        self,
    ):
        self.pacote = object()

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            with self.assertRaises(ValueError):
                self.executar_consulta()

        cliente.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_callback_invalido_nao_chama_api(self):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            with self.assertRaisesRegex(
                ValueError,
                "callback de monitoramento",
            ):

                ci.gerar_resposta(
                    self.pergunta,
                    self.pacote,
                    self.chave,
                    self.modelo,
                    ao_registrar_chamada=123,
                )

        cliente.assert_not_called()

    def test_falha_callback_nao_impede_resposta(self):
        callback = MagicMock(
            side_effect=RuntimeError(
                "Falha no monitoramento."
            )
        )

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            self.configurar_cliente(cliente)

            with self.assertLogs(
                ci.LOGGER,
                level="WARNING",
            ):

                resultado = ci.gerar_resposta(
                    self.pergunta,
                    self.pacote,
                    self.chave,
                    self.modelo,
                    ao_registrar_chamada=callback,
                )

        callback.assert_called_once()

        self.assertEqual(
            resultado.status,
            "sem_evidencia",
        )

    def test_falha_callback_preserva_erro_original(
        self,
    ):
        callback = MagicMock(
            side_effect=RuntimeError(
                "Falha no monitoramento."
            )
        )

        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            gerar = self.configurar_cliente(
                cliente
            )

            gerar.side_effect = ValueError(
                "Erro original da API."
            )

            with self.assertLogs(
                ci.LOGGER,
                level="WARNING",
            ):

                with self.assertRaisesRegex(
                    ValueError,
                    "Erro original da API",
                ):

                    ci.gerar_resposta(
                        self.pergunta,
                        self.pacote,
                        self.chave,
                        self.modelo,
                        ao_registrar_chamada=callback,
                    )

        callback.assert_called_once()

    def test_falha_na_criacao_cliente_nao_conta_chamada(
        self,
    ):
        with patch.object(
            ci.genai,
            "Client",
            side_effect=RuntimeError(
                "Falha na criação do cliente."
            ),
        ):

            with self.assertRaises(RuntimeError):
                self.executar_consulta()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_cada_chamada_gera_um_registro(self):
        with patch.object(
            ci.genai,
            "Client",
        ) as cliente:

            gerar = self.configurar_cliente(
                cliente
            )

            for _ in range(3):
                self.executar_consulta()

        self.assertEqual(
            gerar.call_count,
            3,
        )

        self.assertEqual(
            len(self.registros),
            3,
        )


if __name__ == "__main__":
    unittest.main()