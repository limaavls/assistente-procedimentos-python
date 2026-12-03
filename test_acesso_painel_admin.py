import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from acesso_painel_admin import (
    VARIAVEL_OPERADORES,
    ErroAcessoPainel,
    autorizar_operador,
    carregar_operadores,
    interpretar_operadores,
)

OPERADORES = frozenset({"ana@panda.com"})


def claims(email="ana@panda.com", verificado=True, **extra):
    dados = {"email": email, "email_verified": verificado, "sub": "1"}
    dados.update(extra)
    return dados


class TestOperadores(unittest.TestCase):
    def test_interpreta_lista(self):
        self.assertEqual(
            interpretar_operadores(" Ana@Panda.com ; bia@panda.com,, sem-arroba ,@x"),
            {"ana@panda.com", "bia@panda.com"},
        )

    def test_lista_vazia(self):
        for valor in (None, "", " , ; "):
            with self.subTest(valor=valor):
                self.assertEqual(interpretar_operadores(valor), frozenset())

    def test_carrega_do_ambiente_ou_do_env(self):
        with tempfile.TemporaryDirectory() as pasta:
            Path(pasta, ".env").write_text(f"{VARIAVEL_OPERADORES}=env@panda.com\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop(VARIAVEL_OPERADORES, None)
                self.assertEqual(carregar_operadores(Path(pasta)), {"env@panda.com"})
            with patch.dict(os.environ, {VARIAVEL_OPERADORES: "amb@panda.com"}):
                self.assertEqual(carregar_operadores(Path(pasta)), {"amb@panda.com"})


class TestAutorizarOperador(unittest.TestCase):
    def test_operador_verificado_entra(self):
        self.assertEqual(autorizar_operador(claims("ANA@panda.com"), OPERADORES).email, "ana@panda.com")

    def test_sem_operadores_configurados_ninguem_entra(self):
        with self.assertRaises(ErroAcessoPainel):
            autorizar_operador(claims(), frozenset())

    def test_recusa_casos_invalidos(self):
        for dados in (
            claims("outro@panda.com"),
            claims(verificado=False),
            claims(verificado="true"),
            {"email": "ana@panda.com", "sub": "1"},
            {"sub": "1"},
            claims(email=""),
        ):
            with self.subTest(dados=dados):
                with self.assertRaises(ErroAcessoPainel):
                    autorizar_operador(dados, OPERADORES)

    def test_recusa_claims_que_nao_sao_mapeamento(self):
        with self.assertRaises(ErroAcessoPainel):
            autorizar_operador(None, OPERADORES)


if __name__ == "__main__":
    unittest.main()
