import unittest
from unittest.mock import patch

import auditoria
import banco
import controle_acesso as ca
import painel_auditoria_corporativa as pac

from modelos import Empresa


class TestPainelAuditoriaCorporativa(
    unittest.TestCase
):

    def setUp(self):
        self.engine = (
            banco.criar_engine_banco(
                "sqlite:///:memory:"
            )
        )

        banco.criar_tabelas(
            self.engine
        )

        self.fabrica = (
            banco.criar_fabrica_sessoes(
                self.engine
            )
        )

    def tearDown(self):
        self.engine.dispose()

    def criar_dados(
        self,
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            empresa = Empresa(
                nome="Empresa Teste",
                slug="empresa-teste",
            )

            sessao.add(
                empresa
            )

            sessao.flush()

            usuario = (
                ca.criar_usuario(
                    sessao,
                    empresa_id=(
                        empresa.id
                    ),
                    nome="Maria",
                    email=(
                        "maria@empresa.com"
                    ),
                    perfil=(
                        "colaborador"
                    ),
                )
            )

            empresa_id = (
                empresa.id
            )

            usuario_id = (
                usuario.id
            )

        return (
            empresa_id,
            usuario_id,
        )

    def test_nome_evento(self):
        self.assertEqual(
            pac.nome_evento(
                "consulta"
            ),
            "Consulta",
        )

        self.assertEqual(
            pac.nome_evento(
                "evento_novo"
            ),
            "evento_novo",
        )

    def test_listar_empresas(self):
        empresa_id, _ = (
            self.criar_dados()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            empresas = (
                pac.listar_empresas(
                    sessao
                )
            )

        self.assertEqual(
            len(
                empresas
            ),
            1,
        )

        self.assertEqual(
            empresas[
                0
            ].id,
            empresa_id,
        )

    def test_empresas_com_mesmo_nome_aparecem_no_seletor(self):
        self.criar_dados()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            sessao.add(
                Empresa(
                    nome="Empresa Teste",
                    slug="empresa-teste-2",
                )
            )

        # A primeira caixa de seleção é a de empresa; o resto da tela não importa.
        with patch.object(
            pac.st,
            "selectbox",
            side_effect=InterruptedError,
        ) as seletor, self.assertRaises(
            InterruptedError
        ):
            pac.renderizar_painel_auditoria(
                self.fabrica
            )

        self.assertEqual(
            sorted(
                seletor.call_args.kwargs[
                    "options"
                ]
            ),
            [
                "Empresa Teste (empresa-teste)",
                "Empresa Teste (empresa-teste-2)",
            ],
        )

    def test_listar_usuarios_empresa(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_dados()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            usuarios = (
                pac.listar_usuarios_empresa(
                    sessao,
                    empresa_id=(
                        empresa_id
                    ),
                )
            )

        self.assertEqual(
            len(
                usuarios
            ),
            1,
        )

        self.assertEqual(
            usuarios[
                0
            ].id,
            usuario_id,
        )

    def test_consultar_registros(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_dados()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            auditoria.registrar_evento(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                evento="login",
            )

            auditoria.registrar_consulta(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                pergunta="Pergunta",
                modo_busca="hibrida",
                status_resposta=(
                    "respondida"
                ),
                consultou_ia=True,
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registros = (
                pac.consultar_registros(
                    sessao,
                    empresa_id=(
                        empresa_id
                    ),
                )
            )

        self.assertEqual(
            len(
                registros
            ),
            2,
        )

    def test_filtra_evento(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_dados()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            auditoria.registrar_evento(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                evento="login",
            )

            auditoria.registrar_evento(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                evento="logout",
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registros = (
                pac.consultar_registros(
                    sessao,
                    empresa_id=(
                        empresa_id
                    ),
                    evento="login",
                )
            )

        self.assertEqual(
            len(
                registros
            ),
            1,
        )

        self.assertEqual(
            registros[
                0
            ].evento,
            "login",
        )

    def test_metricas(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_dados()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            auditoria.registrar_evento(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                evento="login",
            )

            auditoria.registrar_consulta(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                pergunta="Pergunta 1",
                modo_busca="hibrida",
                status_resposta=(
                    "respondida"
                ),
                consultou_ia=True,
            )

            auditoria.registrar_consulta(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                pergunta="Pergunta 2",
                modo_busca="hibrida",
                status_resposta=(
                    "sem_evidencia"
                ),
                consultou_ia=False,
            )

            auditoria.registrar_erro_consulta(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                pergunta="Pergunta 3",
                modo_busca="hibrida",
                detalhes="Erro de teste",
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registros = (
                pac.consultar_registros(
                    sessao,
                    empresa_id=(
                        empresa_id
                    ),
                )
            )

        metricas = (
            pac.calcular_metricas(
                registros
            )
        )

        self.assertEqual(
            metricas[
                "total"
            ],
            4,
        )

        self.assertEqual(
            metricas[
                "consultas"
            ],
            2,
        )

        self.assertEqual(
            metricas[
                "sem_evidencia"
            ],
            1,
        )

        self.assertEqual(
            metricas[
                "erros"
            ],
            1,
        )

        self.assertEqual(
            metricas[
                "logins"
            ],
            1,
        )

    def test_registros_para_tabela(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_dados()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            auditoria.registrar_consulta(
                sessao,
                empresa_id=(
                    empresa_id
                ),
                usuario_id=(
                    usuario_id
                ),
                pergunta=(
                    "Como funciona?"
                ),
                modo_busca=(
                    "semantica"
                ),
                status_resposta=(
                    "respondida"
                ),
                consultou_ia=True,
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registros = (
                pac.consultar_registros(
                    sessao,
                    empresa_id=(
                        empresa_id
                    ),
                )
            )

            linhas = (
                pac.registros_para_tabela(
                    registros
                )
            )

        self.assertEqual(
            len(
                linhas
            ),
            1,
        )

        self.assertEqual(
            linhas[
                0
            ][
                "Usuário"
            ],
            "Maria",
        )

        self.assertEqual(
            linhas[
                0
            ][
                "Modo"
            ],
            "semantica",
        )

        self.assertEqual(
            linhas[
                0
            ][
                "Consultou IA"
            ],
            "Sim",
        )

    def test_limite_invalido(self):
        empresa_id, _ = (
            self.criar_dados()
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            with self.assertRaisesRegex(
                ValueError,
                "Limite inválido",
            ):
                pac.consultar_registros(
                    sessao,
                    empresa_id=(
                        empresa_id
                    ),
                    limite=0,
                )


if __name__ == "__main__":
    unittest.main()