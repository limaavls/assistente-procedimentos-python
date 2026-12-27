import re
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import busca_semantica as bs
from citacoes import TrechoCandidato


class ModeloSimulado:
    """Vetores didáticos, sem avaliação do modelo real."""

    max_seq_length = 512

    def __init__(self):
        self.chamadas = []

    def tokenizer(self, texto, **opcoes):
        posicoes = [
            (item.start(), item.end())
            for item in re.finditer(r"\S+", texto)
        ]

        extras = (
            2
            if opcoes.get("add_special_tokens")
            else 0
        )

        return {
            "offset_mapping": posicoes,
            "input_ids": list(
                range(
                    len(posicoes) + extras
                )
            ),
        }

    def encode(self, textos, **opcoes):
        self.chamadas.append(
            list(textos)
        )

        return [
            [1.0, 0.0]
            if any(
                palavra in texto
                for palavra in (
                    "frequência",
                    "jornada",
                )
            )
            else [0.0, 1.0]
            for texto in textos
        ]


class TestBuscaSemantica(unittest.TestCase):

    def setUp(self):
        self.modelo = ModeloSimulado()

        self.indice = bs.IndiceSemantico(
            self.modelo
        )

        self.docs = [
            (
                Path("material.txt"),
                "Solicitação de material.",
            ),
            (
                Path("ponto.txt"),
                "Correção de frequência.",
            ),
        ]

    def test_recortes_preservam_texto_e_sobreposicao(self):
        texto = (
            "um dois três quatro cinco seis"
        )

        partes = bs.dividir_texto(
            texto,
            self.modelo.tokenizer,
            4,
            1,
        )

        self.assertEqual(
            partes,
            [
                (
                    "um dois três quatro",
                    0,
                    19,
                ),
                (
                    "quatro cinco seis",
                    13,
                    30,
                ),
            ],
        )

        for trecho, inicio, fim in partes:
            self.assertEqual(
                texto[inicio:fim],
                trecho,
            )

    def test_parametros_de_recorte_invalidos(self):
        with self.assertRaises(ValueError):
            bs.dividir_texto(
                "texto",
                self.modelo.tokenizer,
                3,
                3,
            )

    def test_ordena_por_vetores_e_preserva_fonte(self):
        resultado = self.indice.buscar(
            self.docs,
            "Ajustar jornada",
        )

        self.assertEqual(
            resultado[0][0],
            Path("ponto.txt"),
        )

        self.assertEqual(
            resultado[0][1],
            "Correção de frequência.",
        )

        self.assertTrue(
            resultado[0][2]
        )

        primeiro_trecho = (
            resultado[0][2][0]
        )

        self.assertIsInstance(
            primeiro_trecho,
            TrechoCandidato,
        )

        self.assertEqual(
            primeiro_trecho.texto,
            "Correção de frequência.",
        )

        self.assertEqual(
            primeiro_trecho.inicio,
            0,
        )

        self.assertEqual(
            primeiro_trecho.fim,
            len(
                "Correção de frequência."
            ),
        )

        self.assertEqual(
            primeiro_trecho.indice_recorte,
            1,
        )

    def test_aplica_prefixos_do_modelo(self):
        self.indice.buscar(
            self.docs,
            "jornada",
        )

        self.assertTrue(
            all(
                texto.startswith(
                    "passage: "
                )
                for texto
                in self.modelo.chamadas[0]
            )
        )

        self.assertEqual(
            self.modelo.chamadas[1],
            ["query: jornada"],
        )

    def test_reutiliza_vetores_da_mesma_base(self):
        self.indice.buscar(
            self.docs,
            "jornada",
        )

        self.indice.buscar(
            self.docs,
            "material",
        )

        chamadas_base = [
            chamada
            for chamada
            in self.modelo.chamadas
            if chamada
            and chamada[0].startswith(
                "passage: "
            )
        ]

        self.assertEqual(
            len(chamadas_base),
            1,
        )

    def test_alteracao_ou_exclusao_atualiza_base(self):
        self.indice.buscar(
            self.docs,
            "jornada",
        )

        novos = [
            (
                Path("ponto.txt"),
                "Nova regra de frequência.",
            )
        ]

        resultado = self.indice.buscar(
            novos,
            "jornada",
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0][1],
            "Nova regra de frequência.",
        )

        self.assertEqual(
            self.indice.buscar(
                [],
                "jornada",
            ),
            [],
        )

    def test_entradas_vazias_nao_codificam(self):
        self.assertEqual(
            self.indice.buscar(
                [],
                "material",
            ),
            [],
        )

        self.assertEqual(
            self.indice.buscar(
                self.docs,
                "",
            ),
            [],
        )

        self.assertEqual(
            self.indice.buscar(
                self.docs,
                "???",
            ),
            [],
        )

        self.assertEqual(
            self.modelo.chamadas,
            [],
        )

    def test_limita_documentos_e_trechos(self):
        documentos = [
            (
                Path(
                    f"doc{numero}.txt"
                ),
                "material " * 600,
            )
            for numero in range(5)
        ]

        resultado = self.indice.buscar(
            documentos,
            "material",
        )

        self.assertEqual(
            len(resultado),
            3,
        )

        self.assertTrue(
            all(
                len(item[2]) == 2
                for item in resultado
            )
        )

        self.assertTrue(
            all(
                isinstance(
                    trecho,
                    TrechoCandidato,
                )
                for item in resultado
                for trecho in item[2]
            )
        )

    def _trechos_codificados(self):
        return [
            texto
            for chamada in self.modelo.chamadas
            for texto in chamada
            if texto.startswith("passage: ")
        ]

    def test_base_com_mais_de_500_trechos_funciona(self):
        documentos = [
            (Path(f"doc{numero}.txt"), f"material {numero}")
            for numero in range(600)
        ]
        documentos.append((Path("ponto.txt"), "Correção de frequência."))

        resultado = self.indice.buscar(documentos, "jornada")

        self.assertEqual(resultado[0][0], Path("ponto.txt"))

    def test_alternar_empresas_nao_recodifica_nem_mistura(self):
        outra = [(Path("outra.txt"), "Regra de frequência da outra.")]

        for documentos in (self.docs, outra, self.docs, outra):
            resultado = self.indice.buscar(documentos, "jornada")
            self.assertLessEqual(
                {item[0] for item in resultado},
                {caminho for caminho, _ in documentos},
            )

        self.assertEqual(len(self._trechos_codificados()), 3)

    def test_alterar_um_documento_recodifica_so_ele(self):
        self.indice.buscar(self.docs, "jornada")
        self.modelo.chamadas.clear()

        self.indice.buscar(
            [self.docs[0], (Path("ponto.txt"), "Nova regra.")],
            "jornada",
        )

        self.assertEqual(
            self._trechos_codificados(),
            ["passage: Nova regra."],
        )

    def test_cache_descarta_o_mais_antigo_ao_passar_do_limite(self):
        antigo = [(Path("antigo.txt"), "Texto antigo.")]

        with patch.object(bs, "MAX_TRECHOS_CACHE", 2):
            self.indice.buscar(antigo, "jornada")
            self.indice.buscar(self.docs, "jornada")
            self.modelo.chamadas.clear()
            self.indice.buscar(self.docs, "jornada")
            self.assertEqual(self._trechos_codificados(), [])
            self.indice.buscar(antigo, "jornada")

        self.assertEqual(
            self._trechos_codificados(),
            ["passage: Texto antigo."],
        )

    def test_rejeita_pergunta_longa_sem_truncar(self):
        with self.assertRaises(ValueError):
            self.indice.buscar(self.docs, "jornada " * 600)

    def test_rejeita_vetor_invalido(self):
        with patch.object(
            self.modelo,
            "encode",
            return_value=[
                [
                    float("nan"),
                    0.0,
                ]
            ],
        ):
            with self.assertRaises(
                ValueError
            ):
                self.indice.buscar(
                    [
                        self.docs[0]
                    ],
                    "material",
                )


class TestObterIndice(unittest.TestCase):
    def setUp(self):
        bs._criar_indice.cache_clear()
        self.addCleanup(bs._criar_indice.cache_clear)

    def test_sem_autorizacao_nao_baixa_o_modelo(self):
        with (
            patch.dict("os.environ"),
            patch.object(
                bs, "carregar_modelo", side_effect=OSError("sem modelo")
            ) as carregar,
        ):
            bs.os.environ.pop(bs.VARIAVEL_DOWNLOAD, None)
            with self.assertRaises(OSError):
                bs.obter_indice()

        carregar.assert_called_once_with()

    def test_com_autorizacao_baixa_somente_se_faltar(self):
        modelo = ModeloSimulado()

        with (
            patch.dict("os.environ", {bs.VARIAVEL_DOWNLOAD: "1"}),
            patch.object(
                bs, "carregar_modelo", side_effect=[OSError("sem modelo"), modelo]
            ) as carregar,
        ):
            self.assertIs(bs.obter_indice().modelo, modelo)

        self.assertEqual(
            [chamada.kwargs for chamada in carregar.call_args_list],
            [{}, {"permitir_download": True}],
        )

        bs._criar_indice.cache_clear()
        with (
            patch.dict("os.environ", {bs.VARIAVEL_DOWNLOAD: "1"}),
            patch.object(
                bs, "carregar_modelo", return_value=modelo
            ) as carregar,
        ):
            bs.obter_indice()

        carregar.assert_called_once_with()

    def test_pedidos_simultaneos_carregam_um_so_modelo(self):
        def carregar():
            time.sleep(0.05)
            return ModeloSimulado()

        with patch.object(bs, "carregar_modelo", side_effect=carregar) as carregador:
            with ThreadPoolExecutor(4) as executor:
                indices = list(executor.map(lambda _: bs.obter_indice(), range(4)))

        carregador.assert_called_once_with()
        self.assertEqual(len({id(indice) for indice in indices}), 1)


if __name__ == "__main__":
    unittest.main()