import unittest

import auditoria
import banco
import controle_acesso as ca

from modelos import (
    Empresa,
)


class TestAuditoria(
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

    def criar_empresa_usuario(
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
                    empresa_id=empresa.id,
                    nome="Maria",
                    email="maria@empresa.com",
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

    def test_registra_login(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_empresa_usuario()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registro = (
                auditoria.registrar_evento(
                    sessao,
                    empresa_id=empresa_id,
                    usuario_id=usuario_id,
                    evento="login",
                )
            )

            registro_id = (
                registro.id
            )

        self.assertTrue(
            registro_id
        )

    def test_registra_consulta(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_empresa_usuario()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registro = (
                auditoria.registrar_consulta(
                    sessao,
                    empresa_id=empresa_id,
                    usuario_id=usuario_id,
                    pergunta=(
                        "Como solicitar crachá?"
                    ),
                    modo_busca="hibrida",
                    status_resposta=(
                        "respondida"
                    ),
                    consultou_ia=True,
                )
            )

            self.assertEqual(
                registro.evento,
                "consulta",
            )

            self.assertTrue(
                registro.consultou_ia
            )

    def test_sem_evidencia_usa_evento_especifico(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_empresa_usuario()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registro = (
                auditoria.registrar_consulta(
                    sessao,
                    empresa_id=empresa_id,
                    usuario_id=usuario_id,
                    pergunta="Pergunta sem resposta",
                    modo_busca="semantica",
                    status_resposta=(
                        "sem_evidencia"
                    ),
                    consultou_ia=False,
                )
            )

            self.assertEqual(
                registro.evento,
                "consulta_sem_evidencia",
            )

    def test_rejeita_evento_invalido(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_empresa_usuario()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            with self.assertRaisesRegex(
                auditoria.ErroAuditoria,
                "não permitido",
            ):
                auditoria.registrar_evento(
                    sessao,
                    empresa_id=empresa_id,
                    usuario_id=usuario_id,
                    evento="evento_inventado",
                )

    def test_rejeita_usuario_de_outra_empresa(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_empresa_usuario()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            outra = Empresa(
                nome="Outra Empresa",
                slug="outra-empresa",
            )

            sessao.add(
                outra
            )

            sessao.flush()

            outra_id = (
                outra.id
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            with self.assertRaisesRegex(
                auditoria.ErroAuditoria,
                "não pertence",
            ):
                auditoria.registrar_evento(
                    sessao,
                    empresa_id=outra_id,
                    usuario_id=usuario_id,
                    evento="login",
                )

    def test_lista_auditoria_da_empresa(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_empresa_usuario()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            auditoria.registrar_evento(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                evento="login",
            )

            auditoria.registrar_consulta(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                pergunta="Pergunta",
                modo_busca="palavras",
                status_resposta="respondida",
                consultou_ia=True,
            )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            registros = (
                auditoria.listar_auditoria_empresa(
                    sessao,
                    empresa_id=empresa_id,
                )
            )

        self.assertEqual(
            len(
                registros
            ),
            2,
        )

    def test_limite_invalido(self):
        (
            empresa_id,
            usuario_id,
        ) = self.criar_empresa_usuario()

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:
            with self.assertRaises(
                auditoria.ErroAuditoria
            ):
                auditoria.listar_auditoria_empresa(
                    sessao,
                    empresa_id=empresa_id,
                    limite=0,
                )


if __name__ == "__main__":
    unittest.main()