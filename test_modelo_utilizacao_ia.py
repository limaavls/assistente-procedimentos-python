import unittest

from sqlalchemy import event, inspect, select
from sqlalchemy.exc import IntegrityError

import banco

from modelos import (
    Empresa,
    Usuario,
    RegistroUtilizacaoIA,
)


class TestModeloUtilizacaoIA(unittest.TestCase):

    def setUp(self):
        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        @event.listens_for(self.engine, "connect")
        def ativar_chaves_estrangeiras(
            conexao,
            registro,
        ):
            cursor = conexao.cursor()

            cursor.execute(
                "PRAGMA foreign_keys=ON"
            )

            cursor.close()

        banco.criar_tabelas(self.engine)

        self.fabrica = banco.criar_fabrica_sessoes(
            self.engine
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            empresa = Empresa(
                nome="Empresa Teste",
                slug="empresa-teste",
            )

            sessao.add(empresa)
            sessao.flush()

            usuario = Usuario(
                empresa_id=empresa.id,
                nome="Usuário Teste",
                email="usuario@empresa.com",
                perfil="colaborador",
            )

            sessao.add(usuario)
            sessao.flush()

            self.empresa_id = empresa.id
            self.usuario_id = usuario.id

    def tearDown(self):
        self.engine.dispose()

    def criar_registro(self, **alteracoes):

        dados = {
            "empresa_id": self.empresa_id,
            "usuario_id": self.usuario_id,
            "provedor": "gemini",
            "modelo": "gemini-modelo-teste",
            "sucesso": True,
            "tokens_entrada": 1000,
            "tokens_saida": 200,
            "tokens_total": 1300,
            "tokens_pensamento": 100,
            "tokens_cache": 0,
            "duracao_ms": 1500.0,
            "tipo_erro": None,
            "codigo_erro": None,
        }

        dados.update(alteracoes)

        return RegistroUtilizacaoIA(**dados)

    def salvar_registro(self, **alteracoes):

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = self.criar_registro(
                **alteracoes
            )

            sessao.add(registro)
            sessao.flush()

            return registro.id

    def verificar_rejeicao(self, **alteracoes):

        with self.assertRaises(IntegrityError):

            self.salvar_registro(
                **alteracoes
            )

    def test_criacao_da_tabela(self):

        tabelas = inspect(
            self.engine
        ).get_table_names()

        self.assertIn(
            "registros_utilizacao_ia",
            tabelas,
        )

    def test_preserva_tabelas_existentes(self):

        tabelas = inspect(
            self.engine
        ).get_table_names()

        esperadas = {
            "empresas",
            "areas",
            "usuarios",
            "usuario_areas",
            "documentos_corporativos",
            "versoes_documento",
            "registros_auditoria",
            "registros_utilizacao_ia",
        }

        self.assertTrue(
            esperadas.issubset(
                set(tabelas)
            )
        )

    def test_colunas_da_tabela(self):

        colunas = inspect(
            self.engine
        ).get_columns(
            "registros_utilizacao_ia"
        )

        nomes = {
            coluna["name"]
            for coluna in colunas
        }

        esperadas = {
            "id",
            "empresa_id",
            "usuario_id",
            "provedor",
            "modelo",
            "sucesso",
            "tokens_entrada",
            "tokens_saida",
            "tokens_total",
            "tokens_pensamento",
            "tokens_cache",
            "duracao_ms",
            "tipo_erro",
            "codigo_erro",
            "criado_em_utc",
        }

        self.assertEqual(
            nomes,
            esperadas,
        )

    def test_cria_registro_com_sucesso(self):

        registro_id = self.salvar_registro()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertIsNotNone(registro)

            self.assertTrue(registro.sucesso)

            self.assertEqual(
                registro.provedor,
                "gemini",
            )

            self.assertEqual(
                registro.modelo,
                "gemini-modelo-teste",
            )

            self.assertEqual(
                registro.tokens_total,
                1300,
            )

    def test_cria_registro_com_erro(self):

        registro_id = self.salvar_registro(
            sucesso=False,
            tipo_erro="ErroAPI",
            codigo_erro=429,
            tokens_entrada=None,
            tokens_saida=None,
            tokens_total=None,
            tokens_pensamento=None,
            tokens_cache=None,
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertFalse(registro.sucesso)

            self.assertEqual(
                registro.tipo_erro,
                "ErroAPI",
            )

            self.assertEqual(
                registro.codigo_erro,
                429,
            )

            self.assertFalse(
                registro.possui_metadados
            )

    def test_tokens_nulos_sao_permitidos(self):

        registro_id = self.salvar_registro(
            tokens_entrada=None,
            tokens_saida=None,
            tokens_total=None,
            tokens_pensamento=None,
            tokens_cache=None,
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertIsNone(
                registro.tokens_total
            )

            self.assertFalse(
                registro.possui_metadados
            )

    def test_zero_tokens_e_permitido(self):

        registro_id = self.salvar_registro(
            tokens_entrada=0,
            tokens_saida=0,
            tokens_total=0,
            tokens_pensamento=0,
            tokens_cache=0,
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertEqual(
                registro.tokens_total,
                0,
            )

            self.assertTrue(
                registro.possui_metadados
            )

    def test_metadados_parciais(self):

        registro_id = self.salvar_registro(
            tokens_entrada=500,
            tokens_saida=None,
            tokens_total=None,
            tokens_pensamento=None,
            tokens_cache=None,
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertTrue(
                registro.possui_metadados
            )

            self.assertEqual(
                registro.tokens_entrada,
                500,
            )

            self.assertIsNone(
                registro.tokens_total
            )

    def test_rejeita_tokens_entrada_negativos(self):

        self.verificar_rejeicao(
            tokens_entrada=-1
        )

    def test_rejeita_tokens_saida_negativos(self):

        self.verificar_rejeicao(
            tokens_saida=-1
        )

    def test_rejeita_tokens_total_negativos(self):

        self.verificar_rejeicao(
            tokens_total=-1
        )

    def test_rejeita_tokens_pensamento_negativos(self):

        self.verificar_rejeicao(
            tokens_pensamento=-1
        )

    def test_rejeita_tokens_cache_negativos(self):

        self.verificar_rejeicao(
            tokens_cache=-1
        )

    def test_rejeita_duracao_negativa(self):

        self.verificar_rejeicao(
            duracao_ms=-100
        )

    def test_permite_duracao_zero(self):

        registro_id = self.salvar_registro(
            duracao_ms=0
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertEqual(
                registro.duracao_ms,
                0,
            )

    def test_converte_duracao_para_segundos(self):

        registro = self.criar_registro(
            duracao_ms=2500
        )

        self.assertEqual(
            registro.duracao_segundos,
            2.5,
        )

    def test_rejeita_modelo_vazio(self):

        self.verificar_rejeicao(
            modelo=""
        )

    def test_rejeita_modelo_apenas_espacos(self):

        self.verificar_rejeicao(
            modelo="   "
        )

    def test_rejeita_provedor_vazio(self):

        self.verificar_rejeicao(
            provedor=""
        )

    def test_rejeita_provedor_apenas_espacos(self):

        self.verificar_rejeicao(
            provedor="   "
        )

    def test_rejeita_codigo_http_inferior(self):

        self.verificar_rejeicao(
            sucesso=False,
            tipo_erro="ErroAPI",
            codigo_erro=99,
        )

    def test_rejeita_codigo_http_superior(self):

        self.verificar_rejeicao(
            sucesso=False,
            tipo_erro="ErroAPI",
            codigo_erro=600,
        )

    def test_rejeita_sucesso_com_tipo_erro(self):

        self.verificar_rejeicao(
            sucesso=True,
            tipo_erro="ErroAPI",
        )

    def test_rejeita_sucesso_com_codigo_erro(self):

        self.verificar_rejeicao(
            sucesso=True,
            codigo_erro=429,
        )

    def test_rejeita_falha_sem_tipo_erro(self):

        self.verificar_rejeicao(
            sucesso=False,
            tipo_erro=None,
        )

    def test_permite_falha_sem_codigo_http(self):

        registro_id = self.salvar_registro(
            sucesso=False,
            tipo_erro="TimeoutError",
            codigo_erro=None,
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertFalse(
                registro.sucesso
            )

            self.assertIsNone(
                registro.codigo_erro
            )

    def test_rejeita_empresa_inexistente(self):

        self.verificar_rejeicao(
            empresa_id="empresa-inexistente"
        )

    def test_rejeita_usuario_inexistente(self):

        self.verificar_rejeicao(
            usuario_id="usuario-inexistente"
        )

    def test_permite_usuario_nulo(self):

        registro_id = self.salvar_registro(
            usuario_id=None
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertIsNone(
                registro.usuario_id
            )

    def test_relacionamento_com_empresa(self):

        registro_id = self.salvar_registro()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            empresa = sessao.get(
                Empresa,
                self.empresa_id,
            )

            registros = (
                empresa.registros_utilizacao_ia
            )

            self.assertEqual(
                len(registros),
                1,
            )

            self.assertEqual(
                registros[0].id,
                registro_id,
            )

    def test_relacionamento_com_usuario(self):

        registro_id = self.salvar_registro()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            usuario = sessao.get(
                Usuario,
                self.usuario_id,
            )

            registros = (
                usuario.registros_utilizacao_ia
            )

            self.assertEqual(
                len(registros),
                1,
            )

            self.assertEqual(
                registros[0].id,
                registro_id,
            )

    def test_exclusao_usuario_preserva_registro(self):

        registro_id = self.salvar_registro()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            usuario = sessao.get(
                Usuario,
                self.usuario_id,
            )

            sessao.delete(usuario)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertIsNotNone(
                registro
            )

            self.assertIsNone(
                registro.usuario_id
            )

            self.assertEqual(
                registro.empresa_id,
                self.empresa_id,
            )

            self.assertEqual(
                registro.tokens_total,
                1300,
            )

    def test_exclusao_empresa_remove_registros(self):

        self.salvar_registro()
        self.salvar_registro()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            empresa = sessao.get(
                Empresa,
                self.empresa_id,
            )

            sessao.delete(empresa)

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registros = sessao.scalars(
                select(
                    RegistroUtilizacaoIA
                )
            ).all()

            self.assertEqual(
                len(registros),
                0,
            )

    def test_identificadores_unicos(self):

        primeiro = self.salvar_registro()

        segundo = self.salvar_registro()

        self.assertNotEqual(
            primeiro,
            segundo,
        )

        self.assertEqual(
            len(primeiro),
            36,
        )

        self.assertEqual(
            len(segundo),
            36,
        )

    def test_data_de_criacao_automatica(self):

        registro_id = self.salvar_registro()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = sessao.get(
                RegistroUtilizacaoIA,
                registro_id,
            )

            self.assertIsNotNone(
                registro.criado_em_utc
            )

    def test_indices_de_monitoramento(self):

        indices = inspect(
            self.engine
        ).get_indexes(
            "registros_utilizacao_ia"
        )

        nomes = {
            indice["name"]
            for indice in indices
        }

        esperados = {
            "ix_utilizacao_ia_empresa_periodo",
            "ix_utilizacao_ia_usuario_periodo",
            "ix_utilizacao_ia_modelo_periodo",
        }

        self.assertTrue(
            esperados.issubset(nomes)
        )

    def test_nao_possui_colunas_sensiveis(self):

        colunas = inspect(
            self.engine
        ).get_columns(
            "registros_utilizacao_ia"
        )

        nomes = {
            coluna["name"]
            for coluna in colunas
        }

        proibidos = {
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
            nomes.isdisjoint(proibidos)
        )


if __name__ == "__main__":
    unittest.main()