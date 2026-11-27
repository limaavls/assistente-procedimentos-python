import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import assistente_corporativo as ac
import consulta_ia as ci
import monitoramento_ia as mi


class TestAssistenteCorporativoMonitoramento(
    unittest.TestCase
):

    def setUp(self):

        self.sessao = MagicMock()

        self.usuario_id = "usuario-teste"

        self.pergunta = (
            "Como realizar a limpeza?"
        )

        self.modo = "lexical"

        self.chave = "chave-ficticia"

        self.modelo = "gemini-modelo-teste"

        self.registros = []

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

        self.assertTrue(resultados)

        self.resultado_busca = SimpleNamespace(
            modo=self.modo,
            resultados_busca=tuple(resultados),
        )

        self.apresentacao = (
            ac.apresentacao_sem_evidencia()
        )

        self.apresentacao_validada = object()

        self.chamada = mi.RegistroChamadaIA(
            modelo=self.modelo,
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

        self.chamada_erro = mi.RegistroChamadaIA(
            modelo=self.modelo,
            sucesso=False,
            duracao_ms=2000.0,
            consumo=mi.ConsumoTokens(),
            tipo_erro="ErroAPI",
            codigo_erro=429,
        )

        self.busca = self.iniciar_mock(
            "buscar_documentos_corporativos",
            return_value=self.resultado_busca,
        )

        self.gerar = self.iniciar_mock(
            "gerar_resposta",
            side_effect=self.simular_gemini,
        )

        self.montar_apresentacao = (
            self.iniciar_mock(
                "montar_apresentacao_corporativa",
                return_value=self.apresentacao,
            )
        )

    def iniciar_mock(self, nome, **kwargs):

        substituicao = patch.object(
            ac,
            nome,
            **kwargs,
        )

        mock = substituicao.start()

        self.addCleanup(
            substituicao.stop
        )

        return mock

    def simular_gemini(
        self,
        pergunta,
        pacote,
        chave,
        modelo,
        *,
        ao_registrar_chamada=None,
    ):

        if ao_registrar_chamada is not None:

            ao_registrar_chamada(
                self.chamada
            )

        return self.apresentacao_validada

    def executar_consulta(self, **alteracoes):

        argumentos = {
            "usuario_id": self.usuario_id,
            "pergunta": self.pergunta,
            "modo": self.modo,
            "chave": self.chave,
            "modelo": self.modelo,
            "ao_registrar_chamada": (
                self.registros.append
            ),
        }

        argumentos.update(alteracoes)

        return ac.executar_consulta_corporativa(
            self.sessao,
            **argumentos,
        )

    def test_encaminha_callback_para_gemini(self):

        callback = self.registros.append

        self.executar_consulta(
            ao_registrar_chamada=callback
        )

        self.gerar.assert_called_once()

        argumentos = (
            self.gerar.call_args.kwargs
        )

        self.assertIs(
            argumentos["ao_registrar_chamada"],
            callback,
        )

    def test_registra_chamada_bem_sucedida(self):

        resultado = self.executar_consulta()

        self.assertTrue(
            resultado.consultou_ia
        )

        self.assertEqual(
            len(self.registros),
            1,
        )

        self.assertTrue(
            self.registros[0].sucesso
        )

    def test_preserva_modelo_utilizado(self):

        self.executar_consulta()

        self.assertEqual(
            self.registros[0].modelo,
            self.modelo,
        )

        self.assertEqual(
            self.gerar.call_args.args[3],
            self.modelo,
        )

    def test_preserva_tokens_da_chamada(self):

        self.executar_consulta()

        consumo = (
            self.registros[0].consumo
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

    def test_preserva_duracao_da_chamada(self):

        self.executar_consulta()

        registro = self.registros[0]

        self.assertEqual(
            registro.duracao_ms,
            1500.0,
        )

        self.assertEqual(
            registro.duracao_segundos,
            1.5,
        )

    def test_funciona_sem_callback(self):

        resultado = self.executar_consulta(
            ao_registrar_chamada=None
        )

        self.assertTrue(
            resultado.consultou_ia
        )

        self.assertEqual(
            self.registros,
            [],
        )

        self.gerar.assert_called_once()

        self.assertNotIn(
            "ao_registrar_chamada",
            self.gerar.call_args.kwargs,
        )

    def test_callback_nao_altera_resultado(self):

        sem_callback = self.executar_consulta(
            ao_registrar_chamada=None
        )

        com_callback = self.executar_consulta()

        self.assertEqual(
            sem_callback,
            com_callback,
        )

    def test_sem_documentos_nao_consulta_ia(self):

        self.resultado_busca.resultados_busca = ()

        resultado = self.executar_consulta()

        self.assertFalse(
            resultado.consultou_ia
        )

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_sem_documentos_nao_registra_consumo(
        self,
    ):

        self.resultado_busca.resultados_busca = ()

        callback = MagicMock()

        self.executar_consulta(
            ao_registrar_chamada=callback
        )

        callback.assert_not_called()

    def test_pergunta_vazia_nao_gera_chamada(self):

        with self.assertRaises(
            ac.ErroAssistenteCorporativo
        ):

            self.executar_consulta(
                pergunta="   "
            )

        self.busca.assert_not_called()

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_pergunta_bloqueada_nao_gera_chamada(
        self,
    ):

        with patch.object(
            ac.sia,
            "validar_pergunta_usuario",
            side_effect=ac.sia.ErroSegurancaIA(
                "Pergunta bloqueada."
            ),
        ):

            with self.assertRaises(
                ac.ErroAssistenteCorporativo
            ):

                self.executar_consulta()

        self.busca.assert_not_called()

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_callback_invalido_bloqueia_consulta(
        self,
    ):

        with self.assertRaisesRegex(
            ac.ErroAssistenteCorporativo,
            "callback de monitoramento",
        ):

            self.executar_consulta(
                ao_registrar_chamada=123
            )

        self.busca.assert_not_called()

        self.gerar.assert_not_called()

    def test_chave_invalida_nao_gera_chamada(self):

        with self.assertRaises(
            ac.ErroAssistenteCorporativo
        ):

            self.executar_consulta(
                chave=""
            )

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_modelo_invalido_nao_gera_chamada(self):

        with self.assertRaises(
            ac.ErroAssistenteCorporativo
        ):

            self.executar_consulta(
                modelo=""
            )

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_documento_invalido_nao_gera_chamada(
        self,
    ):

        self.resultado_busca.resultados_busca = (
            object(),
        )

        with self.assertRaises(
            ac.ErroAssistenteCorporativo
        ):

            self.executar_consulta()

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_erro_na_busca_nao_gera_monitoramento(
        self,
    ):

        self.busca.side_effect = RuntimeError(
            "Falha simulada na busca."
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Falha simulada na busca",
        ):

            self.executar_consulta()

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_erro_preparacao_pacote_nao_gera_chamada(
        self,
    ):

        with patch.object(
            ac,
            "preparar_pacote",
            side_effect=ValueError(
                "Pacote inválido."
            ),
        ):

            with self.assertRaisesRegex(
                ValueError,
                "Pacote inválido",
            ):

                self.executar_consulta()

        self.gerar.assert_not_called()

        self.assertEqual(
            self.registros,
            [],
        )

    def test_preserva_monitoramento_em_erro_api(
        self,
    ):

        def simular_erro(
            pergunta,
            pacote,
            chave,
            modelo,
            *,
            ao_registrar_chamada=None,
        ):

            if ao_registrar_chamada is not None:

                ao_registrar_chamada(
                    self.chamada_erro
                )

            raise RuntimeError(
                "Falha simulada da Gemini."
            )

        self.gerar.side_effect = simular_erro

        with self.assertRaisesRegex(
            RuntimeError,
            "Falha simulada da Gemini",
        ):

            self.executar_consulta()

        self.assertEqual(
            len(self.registros),
            1,
        )

        registro = self.registros[0]

        self.assertFalse(
            registro.sucesso
        )

        self.assertEqual(
            registro.codigo_erro,
            429,
        )

        self.montar_apresentacao.assert_not_called()

    def test_preserva_consumo_em_resposta_rejeitada(
        self,
    ):

        def simular_rejeicao(
            pergunta,
            pacote,
            chave,
            modelo,
            *,
            ao_registrar_chamada=None,
        ):

            if ao_registrar_chamada is not None:

                ao_registrar_chamada(
                    self.chamada
                )

            raise ValueError(
                "Resposta rejeitada pela validação."
            )

        self.gerar.side_effect = simular_rejeicao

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

        self.assertTrue(
            self.registros[0].sucesso
        )

    def test_preserva_consumo_em_erro_apresentacao(
        self,
    ):

        self.montar_apresentacao.side_effect = (
            ValueError(
                "Falha nas citações corporativas."
            )
        )

        with self.assertRaisesRegex(
            ValueError,
            "Falha nas citações corporativas",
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

    def test_multiplas_consultas_geram_registros(
        self,
    ):

        for _ in range(3):

            self.executar_consulta()

        self.assertEqual(
            self.gerar.call_count,
            3,
        )

        self.assertEqual(
            len(self.registros),
            3,
        )

    def test_preserva_identificador_usuario(self):

        resultado = self.executar_consulta()

        self.assertEqual(
            resultado.usuario_id,
            self.usuario_id,
        )

        argumentos = (
            self.busca.call_args.kwargs
        )

        self.assertEqual(
            argumentos["usuario_id"],
            self.usuario_id,
        )

    def test_preserva_pergunta_original(self):

        resultado = self.executar_consulta()

        self.assertEqual(
            resultado.pergunta,
            self.pergunta,
        )

    def test_preserva_resultado_da_busca(self):

        resultado = self.executar_consulta()

        self.assertIs(
            resultado.resultado_busca,
            self.resultado_busca,
        )

    def test_preserva_apresentacao_corporativa(self):

        resultado = self.executar_consulta()

        self.assertIs(
            resultado.apresentacao,
            self.apresentacao,
        )

        self.montar_apresentacao.assert_called_once_with(
            self.apresentacao_validada,
            self.resultado_busca,
        )

    def test_nao_executa_commit_na_sessao_principal(
        self,
    ):

        self.executar_consulta()

        self.sessao.commit.assert_not_called()

    def test_nao_executa_rollback_na_sessao_principal(
        self,
    ):

        self.executar_consulta()

        self.sessao.rollback.assert_not_called()

    def test_erro_api_nao_altera_transacao_principal(
        self,
    ):

        self.gerar.side_effect = RuntimeError(
            "Falha simulada."
        )

        with self.assertRaises(RuntimeError):

            self.executar_consulta()

        self.sessao.commit.assert_not_called()

        self.sessao.rollback.assert_not_called()

    def test_monitoramento_nao_altera_modo_busca(
        self,
    ):

        resultado = self.executar_consulta()

        self.assertEqual(
            resultado.modo,
            self.modo,
        )

        self.assertEqual(
            self.busca.call_args.kwargs["modo"],
            self.modo,
        )

    def test_utiliza_modelo_padrao_quando_ausente(
        self,
    ):

        self.executar_consulta(
            modelo=None
        )

        self.assertEqual(
            self.gerar.call_args.args[3],
            ac.MODELO_PADRAO,
        )


if __name__ == "__main__":
    unittest.main()