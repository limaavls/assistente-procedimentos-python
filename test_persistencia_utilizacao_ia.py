import unittest

from dataclasses import replace
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

import banco
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu
import periodos_metricas as pm

from modelos import (
    Empresa,
    Usuario,
    RegistroUtilizacaoIA,
)


class TestPersistenciaUtilizacaoIA(unittest.TestCase):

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

        self.outro_usuario_id = self.criar_usuario(
            self.outra_empresa_id,
            "joao@outraempresa.com",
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
        ativo=True,
    ):

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            usuario = Usuario(
                empresa_id=empresa_id,
                nome="Usuário Teste",
                email=email,
                perfil="colaborador",
                ativo=ativo,
            )

            sessao.add(usuario)
            sessao.flush()

            return usuario.id

    def salvar(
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

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = pu.registrar_utilizacao_ia(
                sessao,
                **argumentos,
            )

            registro.criado_em_utc = (
                self.referencia
            )

            sessao.flush()

            return registro.id

    def recuperar(
        self,
        registro_id,
        empresa_id=None,
    ):

        if empresa_id is None:
            empresa_id = self.empresa_id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = pu.obter_registro_utilizacao(
                sessao,
                empresa_id=empresa_id,
                registro_id=registro_id,
            )

            if registro is None:
                return None

            return pu.utilizacao_para_dicionario(
                registro
            )

    def listar(self, **alteracoes):

        argumentos = {
            "empresa_id": self.empresa_id,
        }

        argumentos.update(alteracoes)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registros = (
                pu.listar_utilizacao_empresa(
                    sessao,
                    **argumentos,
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

    def alterar_data(
        self,
        registro_id,
        data,
    ):

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            registro.criado_em_utc = data

    def verificar_rejeicao(
        self,
        chamada=None,
        **alteracoes,
    ):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.salvar(
                chamada,
                **alteracoes,
            )

        self.assertEqual(
            self.contar_registros(),
            0,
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

    def test_registra_chamada_com_sucesso(self):

        registro_id = self.salvar()

        dados = self.recuperar(
            registro_id
        )

        self.assertIsNotNone(dados)

        self.assertTrue(
            dados["sucesso"]
        )

        self.assertEqual(
            dados["empresa_id"],
            self.empresa_id,
        )

        self.assertEqual(
            dados["usuario_id"],
            self.usuario_id,
        )

        self.assertEqual(
            dados["modelo"],
            "gemini-modelo-teste",
        )

    def test_preserva_todos_os_tokens(self):

        dados = self.recuperar(
            self.salvar()
        )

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
                    dados[campo],
                    valor,
                )

    def test_registra_chamada_com_erro(self):

        registro_id = self.salvar(
            self.criar_chamada_erro()
        )

        dados = self.recuperar(
            registro_id
        )

        self.assertFalse(
            dados["sucesso"]
        )

        self.assertEqual(
            dados["codigo_erro"],
            429,
        )

        self.assertEqual(
            dados["tipo_erro"],
            "ErroAPI",
        )

    def test_preserva_tokens_desconhecidos(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(),
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertIsNone(
            dados["tokens_total"]
        )

        self.assertFalse(
            dados["possui_metadados"]
        )

    def test_preserva_zero_tokens(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=0,
                tokens_saida=0,
                tokens_total=0,
                tokens_pensamento=0,
                tokens_cache=0,
            ),
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertEqual(
            dados["tokens_total"],
            0,
        )

        self.assertTrue(
            dados["possui_metadados"]
        )

    def test_preserva_metadados_parciais(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_entrada=500
            ),
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertEqual(
            dados["tokens_entrada"],
            500,
        )

        self.assertIsNone(
            dados["tokens_total"]
        )

    def test_permite_registro_sem_usuario(self):

        registro_id = self.salvar(
            usuario_id=None
        )

        dados = self.recuperar(
            registro_id
        )

        self.assertIsNone(
            dados["usuario_id"]
        )

    def test_preserva_historico_usuario_inativo(self):

        usuario_id = self.criar_usuario(
            self.empresa_id,
            "inativo@empresa.com",
            ativo=False,
        )

        registro_id = self.salvar(
            usuario_id=usuario_id
        )

        dados = self.recuperar(
            registro_id
        )

        self.assertEqual(
            dados["usuario_id"],
            usuario_id,
        )

    def test_rejeita_empresa_inexistente(self):

        self.verificar_rejeicao(
            empresa_id="empresa-inexistente"
        )

    def test_rejeita_empresa_invalida(self):

        for valor in (
            None,
            "",
            "   ",
            123,
            "a" * 37,
        ):

            with self.subTest(valor=valor):

                self.verificar_rejeicao(
                    empresa_id=valor
                )

    def test_rejeita_usuario_inexistente(self):

        self.verificar_rejeicao(
            usuario_id="usuario-inexistente"
        )

    def test_rejeita_usuario_invalido(self):

        for valor in (
            "",
            "   ",
            123,
            "a" * 37,
        ):

            with self.subTest(valor=valor):

                self.verificar_rejeicao(
                    usuario_id=valor
                )

    def test_rejeita_usuario_de_outra_empresa(self):

        self.verificar_rejeicao(
            usuario_id=self.outro_usuario_id
        )

    def test_rejeita_registro_invalido(self):

        self.verificar_rejeicao(
            chamada=object()
        )

    def test_rejeita_consumo_invalido(self):

        chamada = replace(
            self.chamada,
            consumo=object(),
        )

        self.verificar_rejeicao(
            chamada
        )

    def test_rejeita_tokens_invalidos(self):

        campos = (
            "tokens_entrada",
            "tokens_saida",
            "tokens_total",
            "tokens_pensamento",
            "tokens_cache",
        )

        valores = (
            -1,
            True,
            10.5,
            "100",
            pu.MAX_BIGINT + 1,
        )

        for campo in campos:

            for valor in valores:

                with self.subTest(
                    campo=campo,
                    valor=valor,
                ):

                    consumo = replace(
                        self.chamada.consumo,
                        **{campo: valor},
                    )

                    chamada = replace(
                        self.chamada,
                        consumo=consumo,
                    )

                    self.verificar_rejeicao(
                        chamada
                    )

    def test_permite_limite_bigint(self):

        chamada = replace(
            self.chamada,
            consumo=mi.ConsumoTokens(
                tokens_total=pu.MAX_BIGINT
            ),
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertEqual(
            dados["tokens_total"],
            pu.MAX_BIGINT,
        )

    def test_rejeita_duracoes_invalidas(self):

        for valor in (
            -100,
            True,
            None,
            "1500",
            float("inf"),
            float("-inf"),
            float("nan"),
            10 ** 1000,
        ):

            with self.subTest(valor=valor):

                chamada = replace(
                    self.chamada,
                    duracao_ms=valor,
                )

                self.verificar_rejeicao(
                    chamada
                )

    def test_arredonda_duracao(self):

        chamada = replace(
            self.chamada,
            duracao_ms=1234.56789,
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertEqual(
            dados["duracao_ms"],
            1234.568,
        )

    def test_permite_duracao_zero(self):

        chamada = replace(
            self.chamada,
            duracao_ms=0,
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertEqual(
            dados["duracao_ms"],
            0.0,
        )

    def test_rejeita_modelo_invalido(self):

        for valor in (
            None,
            "",
            "   ",
            123,
            "a" * 161,
        ):

            with self.subTest(valor=valor):

                chamada = replace(
                    self.chamada,
                    modelo=valor,
                )

                self.verificar_rejeicao(
                    chamada
                )

    def test_rejeita_provedor_invalido(self):

        for valor in (
            None,
            "",
            "   ",
            123,
            "a" * 41,
        ):

            with self.subTest(valor=valor):

                chamada = replace(
                    self.chamada,
                    provedor=valor,
                )

                self.verificar_rejeicao(
                    chamada
                )

    def test_normaliza_espacos_dos_textos(self):

        chamada = replace(
            self.criar_chamada_erro(),
            modelo="  gemini-teste  ",
            provedor="  gemini  ",
            tipo_erro="  ErroAPI  ",
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertEqual(
            dados["modelo"],
            "gemini-teste",
        )

        self.assertEqual(
            dados["provedor"],
            "gemini",
        )

        self.assertEqual(
            dados["tipo_erro"],
            "ErroAPI",
        )

    def test_rejeita_resultado_nao_booleano(self):

        for valor in (
            1,
            0,
            None,
            "True",
        ):

            with self.subTest(valor=valor):

                chamada = replace(
                    self.chamada,
                    sucesso=valor,
                )

                self.verificar_rejeicao(
                    chamada
                )

    def test_rejeita_sucesso_com_informacao_erro(self):

        for alteracao in (
            {"tipo_erro": "ErroAPI"},
            {"codigo_erro": 429},
        ):

            with self.subTest(
                alteracao=alteracao
            ):

                chamada = replace(
                    self.chamada,
                    **alteracao,
                )

                self.verificar_rejeicao(
                    chamada
                )

    def test_rejeita_falha_sem_tipo_erro(self):

        for valor in (
            None,
            "",
            "   ",
            "a" * 121,
        ):

            with self.subTest(valor=valor):

                chamada = replace(
                    self.criar_chamada_erro(),
                    tipo_erro=valor,
                )

                self.verificar_rejeicao(
                    chamada
                )

    def test_rejeita_codigo_http_invalido(self):

        for valor in (
            99,
            600,
            True,
            "429",
            -1,
        ):

            with self.subTest(valor=valor):

                chamada = replace(
                    self.criar_chamada_erro(),
                    codigo_erro=valor,
                )

                self.verificar_rejeicao(
                    chamada
                )

    def test_permite_erro_sem_codigo_http(self):

        chamada = replace(
            self.criar_chamada_erro(),
            codigo_erro=None,
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertFalse(
            dados["sucesso"]
        )

        self.assertIsNone(
            dados["codigo_erro"]
        )

    def test_listagem_vazia(self):

        self.assertEqual(
            self.listar(),
            [],
        )

    def test_listagem_isolada_por_empresa(self):

        primeiro = self.salvar()

        segundo = self.salvar(
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        registros = self.listar()

        registros_outra = self.listar(
            empresa_id=self.outra_empresa_id
        )

        self.assertEqual(
            len(registros),
            1,
        )

        self.assertEqual(
            registros[0]["id"],
            primeiro,
        )

        self.assertEqual(
            len(registros_outra),
            1,
        )

        self.assertEqual(
            registros_outra[0]["id"],
            segundo,
        )

    def test_impede_acesso_individual_outra_empresa(self):

        registro_id = self.salvar(
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        dados = self.recuperar(
            registro_id
        )

        self.assertIsNone(dados)

    def test_recuperar_registro_inexistente(self):

        dados = self.recuperar(
            "registro-inexistente"
        )

        self.assertIsNone(dados)

    def test_filtro_por_usuario(self):

        usuario_id = self.criar_usuario(
            self.empresa_id,
            "carlos@empresa.com",
        )

        self.salvar()

        segundo = self.salvar(
            usuario_id=usuario_id
        )

        registros = self.listar(
            usuario_id=usuario_id
        )

        self.assertEqual(
            len(registros),
            1,
        )

        self.assertEqual(
            registros[0]["id"],
            segundo,
        )

    def test_rejeita_filtro_usuario_outra_empresa(self):

        with self.assertRaises(
            pu.ErroPersistenciaUtilizacaoIA
        ):

            self.listar(
                usuario_id=self.outro_usuario_id
            )

    def test_filtro_por_modelo(self):

        self.salvar()

        chamada = replace(
            self.chamada,
            modelo="gemini-outro-modelo",
        )

        segundo = self.salvar(
            chamada
        )

        registros = self.listar(
            modelo="gemini-outro-modelo"
        )

        self.assertEqual(
            len(registros),
            1,
        )

        self.assertEqual(
            registros[0]["id"],
            segundo,
        )

    def test_filtro_por_provedor(self):

        self.salvar()

        chamada = replace(
            self.chamada,
            provedor="provedor-teste",
        )

        segundo = self.salvar(
            chamada
        )

        registros = self.listar(
            provedor="provedor-teste"
        )

        self.assertEqual(
            len(registros),
            1,
        )

        self.assertEqual(
            registros[0]["id"],
            segundo,
        )

    def test_filtro_por_sucesso(self):

        sucesso_id = self.salvar()

        erro_id = self.salvar(
            self.criar_chamada_erro()
        )

        sucessos = self.listar(
            sucesso=True
        )

        erros = self.listar(
            sucesso=False
        )

        self.assertEqual(
            len(sucessos),
            1,
        )

        self.assertEqual(
            sucessos[0]["id"],
            sucesso_id,
        )

        self.assertEqual(
            len(erros),
            1,
        )

        self.assertEqual(
            erros[0]["id"],
            erro_id,
        )

    def test_filtro_por_periodo(self):

        antigo = self.salvar()

        self.alterar_data(
            antigo,
            self.referencia
            - timedelta(days=30),
        )

        atual = self.salvar()

        periodo = pm.resolver_periodo(
            "hoje",
            referencia=self.referencia,
        )

        registros = self.listar(
            periodo=periodo
        )

        self.assertEqual(
            len(registros),
            1,
        )

        self.assertEqual(
            registros[0]["id"],
            atual,
        )

    def test_limites_do_periodo(self):

        periodo = pm.resolver_periodo(
            "hoje",
            referencia=self.referencia,
        )

        antes = self.salvar()
        inicio = self.salvar()
        ultimo = self.salvar()
        depois = self.salvar()

        self.alterar_data(
            antes,
            periodo.inicio_utc
            - timedelta(microseconds=1),
        )

        self.alterar_data(
            inicio,
            periodo.inicio_utc,
        )

        self.alterar_data(
            ultimo,
            periodo.fim_utc
            - timedelta(microseconds=1),
        )

        self.alterar_data(
            depois,
            periodo.fim_utc,
        )

        registros = self.listar(
            periodo=periodo
        )

        identificadores = {
            item["id"]
            for item in registros
        }

        self.assertEqual(
            identificadores,
            {inicio, ultimo},
        )

    def test_combina_filtros(self):

        self.salvar()

        chamada = replace(
            self.criar_chamada_erro(),
            modelo="gemini-especifico",
        )

        esperado = self.salvar(
            chamada
        )

        self.salvar(
            chamada,
            empresa_id=self.outra_empresa_id,
            usuario_id=self.outro_usuario_id,
        )

        periodo = pm.resolver_periodo(
            "hoje",
            referencia=self.referencia,
        )

        registros = self.listar(
            usuario_id=self.usuario_id,
            provedor="gemini",
            modelo="gemini-especifico",
            sucesso=False,
            periodo=periodo,
        )

        self.assertEqual(
            len(registros),
            1,
        )

        self.assertEqual(
            registros[0]["id"],
            esperado,
        )

    def test_ordenacao_por_data(self):

        primeiro = self.salvar()

        self.alterar_data(
            primeiro,
            self.referencia
            - timedelta(days=1),
        )

        segundo = self.salvar()

        registros = self.listar()

        self.assertEqual(
            registros[0]["id"],
            segundo,
        )

        self.assertEqual(
            registros[1]["id"],
            primeiro,
        )

    def test_limite_da_listagem(self):

        for _ in range(5):
            self.salvar()

        registros = self.listar(
            limite=2
        )

        self.assertEqual(
            len(registros),
            2,
        )

    def test_limite_maximo(self):

        self.assertEqual(
            pu.validar_limite(5000),
            1000,
        )

        self.assertEqual(
            pu.validar_limite(100),
            100,
        )

    def test_rejeita_limites_invalidos(self):

        for valor in (
            0,
            -1,
            True,
            None,
            2.5,
            "100",
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    pu.ErroPersistenciaUtilizacaoIA
                ):

                    self.listar(
                        limite=valor
                    )

    def test_rejeita_filtros_invalidos(self):

        filtros = (
            {"periodo": "hoje"},
            {"sucesso": "True"},
            {"modelo": ""},
            {"provedor": ""},
        )

        for filtro in filtros:

            with self.subTest(filtro=filtro):

                with self.assertRaises(
                    pu.ErroPersistenciaUtilizacaoIA
                ):

                    self.listar(
                        **filtro
                    )

    def test_rollback_preserva_integridade(self):

        with self.assertRaises(RuntimeError):

            with banco.abrir_sessao(
                self.fabrica
            ) as sessao:

                pu.registrar_utilizacao_ia(
                    sessao,
                    empresa_id=self.empresa_id,
                    usuario_id=self.usuario_id,
                    chamada=self.chamada,
                )

                raise RuntimeError(
                    "Simulação de rollback."
                )

        self.assertEqual(
            self.contar_registros(),
            0,
        )

    def test_commit_persiste_registro(self):

        registro_id = self.salvar()

        self.assertEqual(
            self.contar_registros(),
            1,
        )

        self.assertIsNotNone(
            self.recuperar(registro_id)
        )

    def test_nao_armazena_conteudo_sensivel(self):

        mensagem = (
            "CREDENCIAL_FICTICIA_CONFIDENCIAL"
        )

        chamada = mi.criar_registro_erro(
            modelo="gemini-teste",
            erro=RuntimeError(mensagem),
            inicio=10.0,
            fim=11.0,
        )

        dados = self.recuperar(
            self.salvar(chamada)
        )

        self.assertNotIn(
            mensagem,
            str(dados),
        )

        campos_proibidos = {
            "pergunta",
            "resposta",
            "documento",
            "contexto",
            "api_key",
            "senha",
            "credencial",
            "mensagem_erro",
        }

        self.assertTrue(
            set(dados).isdisjoint(
                campos_proibidos
            )
        )

    def test_dicionario_para_painel(self):

        dados = self.recuperar(
            self.salvar()
        )

        self.assertEqual(
            dados["duracao_segundos"],
            1.5,
        )

        self.assertTrue(
            dados["possui_metadados"]
        )

        self.assertIsInstance(
            dados["criado_em_utc"],
            str,
        )

        self.assertIsNone(
            dados["tipo_erro"]
        )

        self.assertIsNone(
            dados["codigo_erro"]
        )

    def test_multiplas_chamadas_independentes(self):

        identificadores = {
            self.salvar()
            for _ in range(5)
        }

        self.assertEqual(
            len(identificadores),
            5,
        )

        self.assertEqual(
            self.contar_registros(),
            5,
        )


if __name__ == "__main__":
    unittest.main()