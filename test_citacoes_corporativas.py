import unittest
from datetime import date
from pathlib import Path

from base_corporativa import (
    DocumentoCorporativoBusca,
)
from busca_corporativa import (
    ResultadoBuscaCorporativa,
)
from citacoes import (
    ApresentacaoResposta,
    FonteApresentada,
)
import citacoes_corporativas as cc


class TestCitacoesCorporativas(
    unittest.TestCase
):

    def setUp(self):
        self.documento = (
            DocumentoCorporativoBusca(
                caminho_virtual=Path(
                    "POP-001__v3.txt"
                ),
                empresa_id="empresa-1",
                documento_id="documento-1",
                versao_id="versao-3",
                codigo="POP-001",
                titulo=(
                    "Higienização da Linha"
                ),
                tipo="POP",
                area="Produção",
                numero_versao=3,
                data_vigencia=date(
                    2026,
                    10,
                    28,
                ),
                texto=(
                    "A higienização deve "
                    "ser realizada diariamente."
                ),
            )
        )

        self.resultado_busca = (
            ResultadoBuscaCorporativa(
                modo="hibrida",
                usuario_id="usuario-1",
                resultados_busca=(),
                fontes={
                    (
                        "pop-001__v3.txt"
                    ): self.documento,
                },
            )
        )

        self.fonte = FonteApresentada(
            identificador="F1",
            documento=(
                "POP-001__v3.txt"
            ),
            localizacao="Página 4",
            trecho=(
                "A higienização deve "
                "ser realizada diariamente."
            ),
            citacoes=[
                (
                    "A higienização deve "
                    "ser realizada diariamente."
                )
            ],
            texto_extraido=False,
        )

        self.apresentacao = (
            ApresentacaoResposta(
                status="respondida",
                mensagem_principal="",
                linhas_itens=[
                    (
                        "A higienização deve "
                        "ser realizada diariamente. [F1]"
                    )
                ],
                fontes_citadas=[
                    self.fonte
                ],
                nao_citados=[],
            )
        )

    def test_enriquece_fonte_validada(self):
        resultado = (
            cc.montar_apresentacao_corporativa(
                self.apresentacao,
                self.resultado_busca,
            )
        )

        self.assertEqual(
            len(
                resultado.fontes
            ),
            1,
        )

        fonte = resultado.fontes[
            0
        ]

        self.assertEqual(
            fonte.codigo,
            "POP-001",
        )

        self.assertEqual(
            fonte.titulo,
            "Higienização da Linha",
        )

        self.assertEqual(
            fonte.versao,
            3,
        )

        self.assertEqual(
            fonte.area,
            "Produção",
        )

    def test_preserva_identificador_interno(self):
        resultado = (
            cc.montar_apresentacao_corporativa(
                self.apresentacao,
                self.resultado_busca,
            )
        )

        self.assertEqual(
            resultado.fontes[
                0
            ].identificador,
            "F1",
        )

    def test_preserva_citacao_validada(self):
        resultado = (
            cc.montar_apresentacao_corporativa(
                self.apresentacao,
                self.resultado_busca,
            )
        )

        self.assertEqual(
            resultado.fontes[
                0
            ].citacoes,
            (
                (
                    "A higienização deve "
                    "ser realizada diariamente."
                ),
            ),
        )

    def test_fonte_sem_metadado_e_rejeitada(self):
        resultado_busca = (
            ResultadoBuscaCorporativa(
                modo="palavras",
                usuario_id="usuario",
                resultados_busca=(),
                fontes={},
            )
        )

        with self.assertRaisesRegex(
            cc.ErroCitacaoCorporativa,
            "metadados",
        ):
            cc.montar_apresentacao_corporativa(
                self.apresentacao,
                resultado_busca,
            )

    def test_formata_data(self):
        self.assertEqual(
            cc.formatar_data_vigencia(
                date(
                    2026,
                    10,
                    28,
                )
            ),
            "28/10/2026",
        )

        self.assertEqual(
            cc.formatar_data_vigencia(
                None
            ),
            "Não informada",
        )

    def test_formata_fonte_profissional(self):
        fonte = (
            cc.FonteCorporativaApresentada(
                identificador="F1",
                codigo="POP-001",
                titulo=(
                    "Higienização da Linha"
                ),
                versao=3,
                area="Produção",
                tipo="POP",
                data_vigencia=date(
                    2026,
                    10,
                    28,
                ),
                localizacao="Página 4",
                trecho="Trecho",
                citacoes=(
                    "Trecho",
                ),
            )
        )

        texto = (
            cc.formatar_fonte_corporativa(
                fonte
            )
        )

        self.assertIn(
            (
                "POP-001 — "
                "Higienização da Linha"
            ),
            texto,
        )

        self.assertIn(
            "Versão: 3",
            texto,
        )

        self.assertIn(
            "Tipo: POP",
            texto,
        )

        self.assertIn(
            "Área: Produção",
            texto,
        )

        self.assertIn(
            (
                "Vigente desde: "
                "28/10/2026"
            ),
            texto,
        )

        self.assertIn(
            "Localização: Página 4",
            texto,
        )

    def test_area_opcional_nao_aparece(self):
        fonte = (
            cc.FonteCorporativaApresentada(
                identificador="F1",
                codigo="POL-001",
                titulo="Política Geral",
                versao=1,
                area=None,
                tipo="POL",
                data_vigencia=None,
                localizacao=(
                    "Sem paginação neste formato."
                ),
                trecho="Trecho",
                citacoes=(
                    "Trecho",
                ),
            )
        )

        texto = (
            cc.formatar_fonte_corporativa(
                fonte
            )
        )

        self.assertNotIn(
            "Área:",
            texto,
        )

        self.assertIn(
            (
                "Vigente desde: "
                "Não informada"
            ),
            texto,
        )

    def test_formata_varias_fontes(self):
        apresentacao = (
            cc.montar_apresentacao_corporativa(
                self.apresentacao,
                self.resultado_busca,
            )
        )

        blocos = (
            cc.formatar_fontes_corporativas(
                apresentacao
            )
        )

        self.assertEqual(
            len(
                blocos
            ),
            1,
        )

        self.assertIn(
            "POP-001",
            blocos[
                0
            ],
        )


if __name__ == "__main__":
    unittest.main()