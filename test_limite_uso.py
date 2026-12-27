import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from unittest.mock import patch

import limite_uso


class TestLimiteUso(unittest.TestCase):

    def setUp(self):
        for substituicao in (
            patch.dict(limite_uso._uso, {"dia": None, "total": 0}),
            patch.object(limite_uso, "LIMITE_DIARIO", 3),
        ):
            substituicao.start()
            self.addCleanup(substituicao.stop)

    def test_bloqueia_depois_do_limite(self):
        self.assertEqual(
            [limite_uso.reservar_consulta() for _ in range(4)],
            [True, True, True, False],
        )

    def test_novo_dia_zera_a_contagem(self):
        limite_uso._uso.update(dia=date(2000, 1, 1), total=3)

        self.assertTrue(limite_uso.reservar_consulta())
        self.assertEqual(limite_uso._uso["total"], 1)

    def test_visitantes_simultaneos_nao_passam_do_limite(self):
        with ThreadPoolExecutor(max_workers=8) as grupo:
            respostas = list(
                grupo.map(lambda _: limite_uso.reservar_consulta(), range(40))
            )

        self.assertEqual(respostas.count(True), 3)


if __name__ == "__main__":
    unittest.main()
