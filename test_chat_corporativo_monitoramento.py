import unittest

from dataclasses import replace
from unittest.mock import patch

from sqlalchemy import func, select

import banco
import chat_corporativo as cc
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu

from modelos import (
    Empresa,
    Usuario,
    RegistroUtilizacaoIA,
)


class TestChatCorporativoMonitoramento(
    unittest.TestCase
):

    def setUp(self):

        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(
            self.engine
        )

        self.fabrica = banco.criar_fabrica_sessoes(
            self.engine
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
            "usuario@empresa.com",
        )

        self.outro_usuario_id = self.criar_usuario(
            self.outra_empresa_id,
            "usuario@outraempresa.com",
        )

        self.pergunta = (
            "Como realizar a limpeza?"
        )

        self.modelo = "gemini-modelo-teste"

        self.resultado_simulado = object()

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

    def executar_consulta(self, **alteracoes):

        argumentos = {
            "empresa_id": self.empresa_id,
            "usuario_id": self.usuario_id,
            "pergunta": self.pergunta,
            "modo": "palavras",
            "chave": "chave-ficticia",
            "modelo": self.modelo,
        }

        argumentos.update(alteracoes)

        return cc.executar_consulta_monitorada(
            self.fabrica,
            **argumentos,
        )

    def listar_registros(
        self,
        empresa_id=None,
    ):

        if empresa_id is None:

            empresa_id = self.empresa_id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registros = (
                pu.listar_utilizacao_empresa(
                    sessao,
                    empresa_id=empresa_id,
                )
            )

            return pu.utilizacoes_para_tabela(
                registros
            )

    def contar_registros(self):

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return sessao.scalar(
                select(
                    func.count(
                        RegistroUtilizacaoIA.id
                    )
                )
            )

    def simular_consulta(
        self,
        sessao,
        *,
        usuario_id,
        pergunta,
        modo,
        chave,
        modelo,
        ao_registrar_chamada,
    ):

        ao_registrar_chamada(
            self.chamada
        )

        return self.resultado_simulado

    def salvar_diretamente(
        self,
        chamada=None,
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

        return cc.registrar_utilizacao_ia_segura(
            self.fabrica,
            **argumentos,
        )

    def test_registra_utilizacao_com_sucesso(self):

        resultado = self.salvar_diretamente()

        self.assertTrue(resultado)

        self.assertEqual(
            self.contar_registros(),
            1,
        )

    def test_preserva_empresa_e_usuario(self):

        self.salvar_diretamente()

        registro = self.listar_registros()[0]

        self.assertEqual(
            registro["empresa_id"],
            self.empresa_id,
        )

        self.assertEqual(
            registro["usuario_id"],
            self.usuario_id,
        )

    def test_preserva_tokens(self):

        self.salvar_diretamente()

        registro = self.listar_registros()[0]

        esperados = {
            "tokens_entrada": 1000,
            "tokens_saida": 200,
            "tokens_total": 1300,
            "tokens_pensamento": 100,
            "tokens_cache": 0,
        }

        for campo, valor in esperados.items():

            with self.subTest(campo=campo):

                self.assertEqual(
                    registro[campo],
                    valor,
                )

    def test_preserva_modelo_e_provedor(self):

        self.salvar_diretamente()

        registro = self.listar_registros()[0]

        self.assertEqual(
            registro["modelo"],
            self.modelo,
        )

        self.assertEqual(
            registro["provedor"],
            "gemini",
        )

    def test_preserva_duracao(self):

        self.salvar_diretamente()

        registro = self.listar_registros()[0]

        self.assertEqual(
            registro["duracao_ms"],
            1500.0,
        )

        self.assertEqual(
            registro["duracao_segundos"],
            1.5,
        )

    def test_persiste_chamada_com_erro(self):

        resultado = self.salvar_diretamente(
            self.chamada_erro
        )

        self.assertTrue(resultado)

        registro = self.listar_registros()[0]

        self.assertFalse(
            registro["sucesso"]
        )

        self.assertEqual(
            registro["codigo_erro"],
            429,
        )

        self.assertEqual(
            registro["tipo_erro"],
            "ErroAPI",
        )

    def test_registro_sem_metadados(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(),
        )

        self.salvar_diretamente(
            chamada
        )

        registro = self.listar_registros()[0]

        self.assertIsNone(
            registro["tokens_total"]
        )

        self.assertFalse(
            registro["possui_metadados"]
        )

    def test_rejeita_usuario_de_outra_empresa(self):

        with self.assertLogs(
            cc.LOGGER,
            level="WARNING",
        ):

            resultado = self.salvar_diretamente(
                usuario_id=self.outro_usuario_id
            )

        self.assertFalse(resultado)

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_rejeita_empresa_inexistente(self):

        with self.assertLogs(
            cc.LOGGER,
            level="WARNING",
        ):

            resultado = self.salvar_diretamente(
                empresa_id="empresa-inexistente"
            )

        self.assertFalse(resultado)

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_rejeita_usuario_inexistente(self):

        with self.assertLogs(
            cc.LOGGER,
            level="WARNING",
        ):

            resultado = self.salvar_diretamente(
                usuario_id="usuario-inexistente"
            )

        self.assertFalse(resultado)

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_persiste_multiplas_chamadas(self):

        quantidade = cc.persistir_chamadas_monitoradas(
            self.fabrica,
            empresa_id=self.empresa_id,
            usuario_id=self.usuario_id,
            chamadas=[
                self.chamada,
                self.chamada,
                self.chamada_erro,
            ],
        )

        self.assertEqual(
            quantidade,
            3,
        )

        self.assertEqual(
            self.contar_registros(),
            3,
        )

    def test_lista_vazia_nao_cria_registros(self):

        quantidade = cc.persistir_chamadas_monitoradas(
            self.fabrica,
            empresa_id=self.empresa_id,
            usuario_id=self.usuario_id,
            chamadas=[],
        )

        self.assertEqual(
            quantidade,
            0,
        )

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_falha_parcial_preserva_registros_validos(self):

        chamada_invalida = replace(
            self.chamada,
            duracao_ms=-100,
        )

        with self.assertLogs(
            cc.LOGGER,
            level="WARNING",
        ):

            quantidade = (
                cc.persistir_chamadas_monitoradas(
                    self.fabrica,
                    empresa_id=self.empresa_id,
                    usuario_id=self.usuario_id,
                    chamadas=[
                        self.chamada,
                        chamada_invalida,
                        self.chamada_erro,
                    ],
                )
            )

        self.assertEqual(
            quantidade,
            2,
        )

        self.assertEqual(
            self.contar_registros(),
            2,
        )

    def test_consulta_monitorada_persiste_consumo(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=self.simular_consulta,
        ):

            resultado = self.executar_consulta()

        self.assertIs(
            resultado,
            self.resultado_simulado,
        )

        self.assertEqual(
            self.contar_registros(),
            1,
        )

    def test_consulta_preserva_argumentos_originais(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=self.simular_consulta,
        ) as executar:

            self.executar_consulta()

        argumentos = executar.call_args.kwargs

        self.assertEqual(
            argumentos["usuario_id"],
            self.usuario_id,
        )

        self.assertEqual(
            argumentos["pergunta"],
            self.pergunta,
        )

        self.assertEqual(
            argumentos["modelo"],
            self.modelo,
        )

        self.assertEqual(
            argumentos["modo"],
            "palavras",
        )

        self.assertEqual(
            argumentos["chave"],
            "chave-ficticia",
        )

        self.assertTrue(
            callable(
                argumentos["ao_registrar_chamada"]
            )
        )

    def test_consulta_sem_ia_nao_cria_registros(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            return_value=self.resultado_simulado,
        ):

            resultado = self.executar_consulta()

        self.assertIs(
            resultado,
            self.resultado_simulado,
        )

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_consulta_bloqueada_nao_cria_registros(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=ValueError(
                "Consulta bloqueada."
            ),
        ):

            with self.assertRaisesRegex(
                ValueError,
                "Consulta bloqueada",
            ):

                self.executar_consulta()

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_consulta_com_erro_api_preserva_registro(self):

        def simular_erro(
            sessao,
            **kwargs,
        ):

            kwargs["ao_registrar_chamada"](
                self.chamada_erro
            )

            raise RuntimeError(
                "Falha simulada da API."
            )

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=simular_erro,
        ):

            with self.assertRaisesRegex(
                RuntimeError,
                "Falha simulada da API",
            ):

                self.executar_consulta()

        self.assertEqual(
            self.contar_registros(),
            1,
        )

        registro = self.listar_registros()[0]

        self.assertFalse(
            registro["sucesso"]
        )

        self.assertEqual(
            registro["codigo_erro"],
            429,
        )

    def test_resposta_rejeitada_preserva_consumo(self):

        def simular_rejeicao(
            sessao,
            **kwargs,
        ):

            kwargs["ao_registrar_chamada"](
                self.chamada
            )

            raise ValueError(
                "Resposta rejeitada."
            )

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=simular_rejeicao,
        ):

            with self.assertRaisesRegex(
                ValueError,
                "Resposta rejeitada",
            ):

                self.executar_consulta()

        registro = self.listar_registros()[0]

        self.assertEqual(
            registro["tokens_total"],
            1300,
        )

        self.assertTrue(
            registro["sucesso"]
        )

    def test_rollback_principal_preserva_consumo(self):

        def simular_rollback(
            sessao,
            **kwargs,
        ):

            empresa = sessao.get(
                Empresa,
                self.empresa_id,
            )

            empresa.nome = (
                "Alteração que será desfeita"
            )

            sessao.flush()

            kwargs["ao_registrar_chamada"](
                self.chamada
            )

            raise RuntimeError(
                "Rollback da consulta principal."
            )

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=simular_rollback,
        ):

            with self.assertRaises(
                RuntimeError
            ):

                self.executar_consulta()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            empresa = sessao.get(
                Empresa,
                self.empresa_id,
            )

            self.assertEqual(
                empresa.nome,
                "Empresa Teste",
            )

        self.assertEqual(
            self.contar_registros(),
            1,
        )

        registro = self.listar_registros()[0]

        self.assertEqual(
            registro["tokens_total"],
            1300,
        )

    def test_persistencia_ocorre_apos_sessao_principal(
        self,
    ):

        ordem = []

        abrir_sessao_original = banco.abrir_sessao

        from contextlib import contextmanager

        @contextmanager
        def sessao_monitorada(fabrica):

            ordem.append("sessao_aberta")

            try:

                with abrir_sessao_original(
                    fabrica
                ) as sessao:

                    yield sessao

            finally:

                ordem.append("sessao_encerrada")

        with patch.object(
            cc.banco,
            "abrir_sessao",
            side_effect=sessao_monitorada,
        ):

            with patch.object(
                cc,
                "executar_consulta_corporativa",
                side_effect=self.simular_consulta,
            ):

                self.executar_consulta()

        self.assertEqual(
            ordem,
            [
                "sessao_aberta",
                "sessao_encerrada",
                "sessao_aberta",
                "sessao_encerrada",
            ],
        )

    def test_falha_persistencia_nao_impede_resposta(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=self.simular_consulta,
        ):

            with patch.object(
                pu,
                "registrar_utilizacao_ia",
                side_effect=RuntimeError(
                    "Banco indisponível."
                ),
            ):

                with self.assertLogs(
                    cc.LOGGER,
                    level="WARNING",
                ):

                    resultado = (
                        self.executar_consulta()
                    )

        self.assertIs(
            resultado,
            self.resultado_simulado,
        )

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_falha_persistencia_preserva_erro_original(
        self,
    ):

        def simular_erro(
            sessao,
            **kwargs,
        ):

            kwargs["ao_registrar_chamada"](
                self.chamada_erro
            )

            raise ValueError(
                "Erro original da consulta."
            )

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=simular_erro,
        ):

            with patch.object(
                pu,
                "registrar_utilizacao_ia",
                side_effect=RuntimeError(
                    "Falha na persistência."
                ),
            ):

                with self.assertLogs(
                    cc.LOGGER,
                    level="WARNING",
                ):

                    with self.assertRaisesRegex(
                        ValueError,
                        "Erro original da consulta",
                    ):

                        self.executar_consulta()

    def test_isolamento_entre_empresas(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=self.simular_consulta,
        ):

            self.executar_consulta()

            for _ in range(3):

                self.executar_consulta(
                    empresa_id=self.outra_empresa_id,
                    usuario_id=self.outro_usuario_id,
                )

        registros_empresa = (
            self.listar_registros()
        )

        registros_outra = (
            self.listar_registros(
                self.outra_empresa_id
            )
        )

        self.assertEqual(
            len(registros_empresa),
            1,
        )

        self.assertEqual(
            len(registros_outra),
            3,
        )

    def test_vinculo_invalido_bloqueia_consulta(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
        ) as executar:

            with self.assertRaises(
                pu.ErroPersistenciaUtilizacaoIA
            ):

                self.executar_consulta(
                    usuario_id=self.outro_usuario_id
                )

        executar.assert_not_called()

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_empresa_inexistente_bloqueia_consulta(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
        ) as executar:

            with self.assertRaises(
                pu.ErroPersistenciaUtilizacaoIA
            ):

                self.executar_consulta(
                    empresa_id="empresa-inexistente"
                )

        executar.assert_not_called()

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_multiplas_chamadas_na_mesma_consulta(self):

        def simular_multiplas(
            sessao,
            **kwargs,
        ):

            callback = kwargs[
                "ao_registrar_chamada"
            ]

            callback(self.chamada)
            callback(self.chamada)
            callback(self.chamada_erro)

            return self.resultado_simulado

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=simular_multiplas,
        ):

            self.executar_consulta()

        self.assertEqual(
            self.contar_registros(),
            3,
        )

    def test_consultas_independentes_sem_duplicacao(self):

        with patch.object(
            cc,
            "executar_consulta_corporativa",
            side_effect=self.simular_consulta,
        ) as executar:

            for _ in range(5):

                self.executar_consulta()

        self.assertEqual(
            executar.call_count,
            5,
        )

        self.assertEqual(
            self.contar_registros(),
            5,
        )

        registros = self.listar_registros()

        identificadores = {
            registro["id"]
            for registro in registros
        }

        self.assertEqual(
            len(identificadores),
            5,
        )

    def test_log_nao_expoe_mensagem_sensivel(self):

        mensagem = (
            "CREDENCIAL_FICTICIA_CONFIDENCIAL"
        )

        with patch.object(
            pu,
            "registrar_utilizacao_ia",
            side_effect=RuntimeError(
                mensagem
            ),
        ):

            with self.assertLogs(
                cc.LOGGER,
                level="WARNING",
            ) as logs:

                resultado = (
                    self.salvar_diretamente()
                )

        self.assertFalse(resultado)

        self.assertNotIn(
            mensagem,
            " ".join(logs.output),
        )

    def test_auditoria_segura_preserva_fluxo(self):

        with patch.object(
            cc.auditoria,
            "registrar_evento",
            side_effect=RuntimeError(
                "Falha simulada de auditoria."
            ),
        ):

            with self.assertLogs(
                cc.LOGGER,
                level="WARNING",
            ):

                resultado = (
                    cc.registrar_auditoria_segura(
                        self.fabrica,
                        empresa_id=self.empresa_id,
                        usuario_id=self.usuario_id,
                        evento="consulta",
                    )
                )

        self.assertFalse(resultado)


if __name__ == "__main__":
    unittest.main()