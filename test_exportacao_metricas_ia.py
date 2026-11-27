import codecs
import csv
import io
import json
import unittest

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import exportacao_metricas_ia as ex


def ler_csv(conteudo):

    texto = conteudo.decode("utf-8-sig")

    return list(
        csv.reader(
            io.StringIO(texto, newline=""),
            delimiter=";",
        )
    )


class TestNormalizacaoNomes(unittest.TestCase):

    def test_nome_simples(self):

        self.assertEqual(
            ex.normalizar_nome_arquivo("Relatorio"),
            "relatorio",
        )

    def test_remove_acentos(self):

        self.assertEqual(
            ex.normalizar_nome_arquivo(
                "Métricas de Utilização"
            ),
            "metricas_de_utilizacao",
        )

    def test_remove_caracteres_especiais(self):

        self.assertEqual(
            ex.normalizar_nome_arquivo(
                "Empresa & Filhos!"
            ),
            "empresa_filhos",
        )

    def test_remove_separadores_de_caminho(self):

        resultado = ex.normalizar_nome_arquivo(
            "../../empresa/relatorio"
        )

        self.assertNotIn("/", resultado)
        self.assertNotIn("\\", resultado)
        self.assertNotIn("..", resultado)

    def test_remove_separadores_windows(self):

        resultado = ex.normalizar_nome_arquivo(
            r"C:\empresa\relatorio"
        )

        self.assertNotIn("\\", resultado)
        self.assertNotIn(":", resultado)

    def test_nome_sem_caracteres_validos(self):

        self.assertEqual(
            ex.normalizar_nome_arquivo("!!!"),
            "relatorio",
        )

    def test_limita_tamanho_nome(self):

        resultado = ex.normalizar_nome_arquivo(
            "a" * 150
        )

        self.assertEqual(
            len(resultado),
            80,
        )

    def test_rejeita_nome_vazio(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.normalizar_nome_arquivo("")

    def test_rejeita_nome_invalido(self):

        for valor in (None, 123, True, []):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ex.ErroExportacaoMetricasIA
                ):

                    ex.normalizar_nome_arquivo(
                        valor
                    )


class TestDatasExportacao(unittest.TestCase):

    def test_preserva_data_utc(self):

        referencia = datetime(
            2026, 11, 27, 15, 30,
            tzinfo=timezone.utc,
        )

        self.assertEqual(
            ex.normalizar_data_utc(referencia),
            referencia,
        )

    def test_converte_horario_brasilia(self):

        referencia = datetime(
            2026, 11, 27, 12, 30,
            tzinfo=timezone(
                timedelta(hours=-3)
            ),
        )

        esperado = datetime(
            2026, 11, 27, 15, 30,
            tzinfo=timezone.utc,
        )

        self.assertEqual(
            ex.normalizar_data_utc(referencia),
            esperado,
        )

    def test_data_sem_timezone(self):

        referencia = datetime(
            2026, 11, 27, 15, 30
        )

        resultado = ex.normalizar_data_utc(
            referencia
        )

        self.assertEqual(
            resultado.tzinfo,
            timezone.utc,
        )

        self.assertEqual(
            resultado.hour,
            15,
        )

    def test_mudanca_de_dia_utc(self):

        referencia = datetime(
            2026, 11, 27, 23, 30,
            tzinfo=timezone(
                timedelta(hours=-3)
            ),
        )

        resultado = ex.normalizar_data_utc(
            referencia
        )

        self.assertEqual(
            resultado.day,
            28,
        )

        self.assertEqual(
            resultado.hour,
            2,
        )

    def test_rejeita_data_invalida(self):

        for valor in (
            None,
            "2026-11-27",
            date(2026, 11, 27),
            123,
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ex.ErroExportacaoMetricasIA
                ):

                    ex.normalizar_data_utc(valor)


class TestNomeArquivoCSV(unittest.TestCase):

    def setUp(self):

        self.referencia = datetime(
            2026, 11, 27, 15, 30,
            tzinfo=timezone.utc,
        )

    def test_gera_nome_completo(self):

        resultado = ex.gerar_nome_arquivo_csv(
            tipo_relatorio="Indicadores Gerais",
            empresa="Empresa Teste",
            periodo="Últimos 30 dias",
            gerado_em=self.referencia,
        )

        self.assertEqual(
            resultado,
            (
                "indicadores_gerais_"
                "empresa_teste_"
                "ultimos_30_dias_"
                "20261127_153000_utc.csv"
            ),
        )

    def test_extensao_csv(self):

        resultado = ex.gerar_nome_arquivo_csv(
            tipo_relatorio="Usuarios",
            empresa="Empresa",
            periodo="Hoje",
        )

        self.assertTrue(
            resultado.endswith(".csv")
        )

    def test_nome_nao_permite_caminhos(self):

        resultado = ex.gerar_nome_arquivo_csv(
            tipo_relatorio="../../relatorio",
            empresa=r"C:\empresa",
            periodo="../hoje",
            gerado_em=self.referencia,
        )

        self.assertNotIn("/", resultado)
        self.assertNotIn("\\", resultado)
        self.assertNotIn("..", resultado)


class TestProtecaoFormulaCSV(unittest.TestCase):

    def test_texto_normal(self):

        self.assertEqual(
            ex.proteger_formula_csv("Maria Silva"),
            "Maria Silva",
        )

    def test_texto_vazio(self):

        self.assertEqual(
            ex.proteger_formula_csv(""),
            "",
        )

    def test_formula_com_igual(self):

        self.assertEqual(
            ex.proteger_formula_csv("=1+1"),
            "'=1+1",
        )

    def test_formula_com_mais(self):

        self.assertEqual(
            ex.proteger_formula_csv("+100"),
            "'+100",
        )

    def test_formula_com_menos(self):

        self.assertEqual(
            ex.proteger_formula_csv("-100"),
            "'-100",
        )

    def test_formula_com_arroba(self):

        self.assertEqual(
            ex.proteger_formula_csv("@SUM(A1:A2)"),
            "'@SUM(A1:A2)",
        )

    def test_formula_apos_espacos(self):

        self.assertEqual(
            ex.proteger_formula_csv("   =1+1"),
            "'   =1+1",
        )

    def test_formula_apos_tab(self):

        self.assertEqual(
            ex.proteger_formula_csv("\t=1+1"),
            "'\t=1+1",
        )

    def test_formula_apos_quebra_linha(self):

        self.assertEqual(
            ex.proteger_formula_csv("\n=1+1"),
            "'\n=1+1",
        )

    def test_formula_apos_retorno_carro(self):

        self.assertEqual(
            ex.proteger_formula_csv("\r=1+1"),
            "'\r=1+1",
        )

    def test_formula_apos_caractere_invisivel(self):

        valor = "\u200b=1+1"

        self.assertEqual(
            ex.proteger_formula_csv(valor),
            "'" + valor,
        )

    def test_formula_apos_bom(self):

        valor = "\ufeff=1+1"

        self.assertEqual(
            ex.proteger_formula_csv(valor),
            "'" + valor,
        )

    def test_caracteres_unicode_formula(self):

        valores = (
            "＝1+1",
            "＋100",
            "－100",
            "＠SUM(A1:A2)",
        )

        for valor in valores:

            with self.subTest(valor=valor):

                self.assertEqual(
                    ex.proteger_formula_csv(valor),
                    "'" + valor,
                )

    def test_tab_inicial_sem_formula(self):

        self.assertEqual(
            ex.proteger_formula_csv("\tTexto"),
            "'\tTexto",
        )

    def test_preserva_arroba_interno(self):

        self.assertEqual(
            ex.proteger_formula_csv(
                "maria@empresa.com"
            ),
            "maria@empresa.com",
        )

    def test_preserva_hifen_interno(self):

        self.assertEqual(
            ex.proteger_formula_csv(
                "gemini-flash-lite"
            ),
            "gemini-flash-lite",
        )

    def test_rejeita_caractere_nulo(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.proteger_formula_csv(
                "Texto\x00invalido"
            )

    def test_rejeita_valor_nao_textual(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.proteger_formula_csv(123)

    def test_protecao_idempotente(self):

        protegido = ex.proteger_formula_csv(
            "=1+1"
        )

        self.assertEqual(
            ex.proteger_formula_csv(protegido),
            protegido,
        )


class TestFormatacaoValoresCSV(unittest.TestCase):

    def test_valor_none(self):

        self.assertEqual(
            ex.formatar_valor_csv(None),
            "",
        )

    def test_inteiro_zero(self):

        self.assertEqual(
            ex.formatar_valor_csv(0),
            "0",
        )

    def test_inteiro_positivo(self):

        self.assertEqual(
            ex.formatar_valor_csv(1500),
            "1500",
        )

    def test_inteiro_negativo(self):

        self.assertEqual(
            ex.formatar_valor_csv(-1500),
            "-1500",
        )

    def test_booleano_verdadeiro(self):

        self.assertEqual(
            ex.formatar_valor_csv(True),
            "Sim",
        )

    def test_booleano_falso(self):

        self.assertEqual(
            ex.formatar_valor_csv(False),
            "Não",
        )

    def test_decimal_positivo(self):

        self.assertEqual(
            ex.formatar_valor_csv(
                Decimal("123.45")
            ),
            "123,45",
        )

    def test_decimal_negativo(self):

        self.assertEqual(
            ex.formatar_valor_csv(
                Decimal("-123.45")
            ),
            "-123,45",
        )

    def test_decimal_preserva_precisao(self):

        self.assertEqual(
            ex.formatar_valor_csv(
                Decimal("0.000000123456789")
            ),
            "0,000000123456789",
        )

    def test_decimal_preserva_zeros_finais(self):

        self.assertEqual(
            ex.formatar_valor_csv(
                Decimal("5.5000")
            ),
            "5,5000",
        )

    def test_decimal_sem_notacao_cientifica(self):

        self.assertEqual(
            ex.formatar_valor_csv(
                Decimal("1E-8")
            ),
            "0,00000001",
        )

    def test_float_decimal(self):

        self.assertEqual(
            ex.formatar_valor_csv(95.25),
            "95,25",
        )

    def test_float_negativo(self):

        self.assertEqual(
            ex.formatar_valor_csv(-12.5),
            "-12,5",
        )

    def test_rejeita_float_nao_finito(self):

        for valor in (
            float("nan"),
            float("inf"),
            float("-inf"),
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ex.ErroExportacaoMetricasIA
                ):

                    ex.formatar_valor_csv(valor)

    def test_rejeita_decimal_nao_finito(self):

        for valor in (
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ex.ErroExportacaoMetricasIA
                ):

                    ex.formatar_valor_csv(valor)

    def test_rejeita_magnitude_excessiva(self):

        for valor in (
            Decimal("1E+1001"),
            Decimal("1E-1001"),
        ):

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ex.ErroExportacaoMetricasIA
                ):

                    ex.formatar_decimal_csv(valor)

    def test_formata_data(self):

        self.assertEqual(
            ex.formatar_valor_csv(
                date(2026, 11, 27)
            ),
            "2026-11-27",
        )

    def test_formata_datetime_utc(self):

        referencia = datetime(
            2026, 11, 27, 15, 30,
            tzinfo=timezone.utc,
        )

        self.assertEqual(
            ex.formatar_valor_csv(referencia),
            "2026-11-27T15:30:00+00:00",
        )

    def test_formata_datetime_brasilia(self):

        referencia = datetime(
            2026, 11, 27, 12, 30,
            tzinfo=timezone(
                timedelta(hours=-3)
            ),
        )

        self.assertEqual(
            ex.formatar_valor_csv(referencia),
            "2026-11-27T15:30:00+00:00",
        )

    def test_texto_potencialmente_perigoso(self):

        self.assertEqual(
            ex.formatar_valor_csv("=1+1"),
            "'=1+1",
        )

    def test_diferencia_numero_de_texto(self):

        self.assertEqual(
            ex.formatar_valor_csv(-100),
            "-100",
        )

        self.assertEqual(
            ex.formatar_valor_csv("-100"),
            "'-100",
        )

    def test_rejeita_tipos_nao_suportados(self):

        valores = (
            [],
            {},
            (),
            b"texto",
            object(),
        )

        for valor in valores:

            with self.subTest(valor=valor):

                with self.assertRaises(
                    ex.ErroExportacaoMetricasIA
                ):

                    ex.formatar_valor_csv(valor)


class TestValidacaoColunas(unittest.TestCase):

    def test_colunas_validas(self):

        self.assertEqual(
            ex.validar_colunas_csv(
                ["Nome", "Consultas"]
            ),
            ("Nome", "Consultas"),
        )

    def test_normaliza_espacos(self):

        self.assertEqual(
            ex.validar_colunas_csv(
                [" Nome ", " Consultas "]
            ),
            ("Nome", "Consultas"),
        )

    def test_rejeita_colunas_vazias(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv([])

    def test_rejeita_colunas_duplicadas(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv(
                ["Nome", "Nome"]
            )

    def test_rejeita_duplicacao_apos_normalizacao(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv(
                ["Nome", " Nome "]
            )

    def test_rejeita_duplicacao_apos_protecao(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv(
                ["=1+1", "'=1+1"]
            )

    def test_rejeita_coluna_sem_nome(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv(
                ["Nome", ""]
            )

    def test_rejeita_coluna_nao_textual(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv(
                ["Nome", 123]
            )

    def test_rejeita_string_como_colecao(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv("Nome")

    def test_rejeita_excesso_de_colunas(self):

        colunas = [
            f"Coluna {indice}"
            for indice in range(201)
        ]

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.validar_colunas_csv(colunas)

    def test_identifica_colunas_automaticamente(self):

        registros = [
            {"Nome": "Maria", "Consultas": 10},
            {"Nome": "Joao", "Logins": 3},
        ]

        self.assertEqual(
            ex.identificar_colunas_csv(registros),
            ("Nome", "Consultas", "Logins"),
        )

    def test_preserva_ordem_colunas(self):

        registros = [
            {"C": 1, "A": 2},
            {"B": 3, "C": 4},
        ]

        self.assertEqual(
            ex.identificar_colunas_csv(registros),
            ("C", "A", "B"),
        )


class TestPreparacaoRegistros(unittest.TestCase):

    def test_prepara_registros_validos(self):

        registros = [
            {"Nome": "Maria"},
            {"Nome": "Joao"},
        ]

        self.assertEqual(
            ex.preparar_registros_csv(registros),
            registros,
        )

    def test_aceita_gerador(self):

        registros = (
            {"Indice": indice}
            for indice in range(5)
        )

        resultado = ex.preparar_registros_csv(
            registros
        )

        self.assertEqual(
            len(resultado),
            5,
        )

    def test_preserva_registros_originais(self):

        registros = [
            {" Nome ": "Maria"}
        ]

        original = deepcopy(registros)

        resultado = ex.preparar_registros_csv(
            registros
        )

        self.assertEqual(
            registros,
            original,
        )

        self.assertEqual(
            resultado,
            [{"Nome": "Maria"}],
        )

    def test_rejeita_registro_invalido(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.preparar_registros_csv(
                ["registro-invalido"]
            )

    def test_rejeita_dicionario_como_colecao(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.preparar_registros_csv(
                {"Nome": "Maria"}
            )

    def test_rejeita_campos_duplicados_normalizados(self):

        registros = [
            {
                "Nome": "Maria",
                " Nome ": "Joao",
            }
        ]

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.preparar_registros_csv(registros)

    def test_rejeita_excesso_de_campos(self):

        registros = [
            {
                f"Campo {indice}": indice
                for indice in range(201)
            }
        ]

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.preparar_registros_csv(registros)

    def test_respeita_limite_de_linhas(self):

        registros = [
            {"Indice": indice}
            for indice in range(5)
        ]

        resultado = ex.preparar_registros_csv(
            registros,
            limite_linhas=5,
        )

        self.assertEqual(
            len(resultado),
            5,
        )

    def test_rejeita_excesso_de_linhas(self):

        registros = [
            {"Indice": indice}
            for indice in range(6)
        ]

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.preparar_registros_csv(
                registros,
                limite_linhas=5,
            )

    def test_rejeita_limites_invalidos(self):

        for limite in (
            0,
            -1,
            True,
            None,
            2.5,
            "100",
            100001,
        ):

            with self.subTest(limite=limite):

                with self.assertRaises(
                    ex.ErroExportacaoMetricasIA
                ):

                    ex.validar_limite_linhas(
                        limite
                    )

    def test_limite_maximo_configurado(self):

        self.assertEqual(
            ex.validar_limite_linhas(100000),
            100000,
        )

    def test_limite_nao_trunca_silenciosamente(self):

        registros = (
            {"Indice": indice}
            for indice in range(10)
        )

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.preparar_registros_csv(
                registros,
                limite_linhas=3,
            )


class TestGeracaoConteudoCSV(unittest.TestCase):

    def setUp(self):

        self.registros = [

            {
                "Nome": "Maria Silva",
                "Consultas": 10,
                "Taxa": 95.25,
                "Custo": Decimal("0.000915"),
            },

            {
                "Nome": "João Santos",
                "Consultas": 0,
                "Taxa": None,
                "Custo": None,
            },
        ]

    def test_gera_conteudo_em_bytes(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            self.registros
        )

        self.assertIsInstance(
            conteudo,
            bytes,
        )

    def test_codificacao_utf8_com_bom(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            self.registros
        )

        self.assertTrue(
            conteudo.startswith(
                codecs.BOM_UTF8
            )
        )

    def test_preserva_acentos(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            self.registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[2][0],
            "João Santos",
        )

    def test_quantidade_linhas_e_colunas(self):

        _, linhas, colunas = (
            ex.gerar_conteudo_csv(
                self.registros
            )
        )

        self.assertEqual(linhas, 2)
        self.assertEqual(colunas, 4)

    def test_cabecalho_csv(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            self.registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[0],
            ["Nome", "Consultas", "Taxa", "Custo"],
        )

    def test_preserva_decimal_brasileiro(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            self.registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1][2],
            "95,25",
        )

        self.assertEqual(
            linhas[1][3],
            "0,000915",
        )

    def test_diferencia_none_e_zero(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            self.registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[2][1],
            "0",
        )

        self.assertEqual(
            linhas[2][2],
            "",
        )

        self.assertEqual(
            linhas[2][3],
            "",
        )

    def test_protege_formula_em_registro(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"Nome": "=1+1"}]
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1][0],
            "'=1+1",
        )

    def test_protege_formula_no_cabecalho(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"=1+1": "Texto"}]
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[0][0],
            "'=1+1",
        )

    def test_preserva_ponto_e_virgula_no_texto(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"Texto": "Maria;João;Ana"}]
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1],
            ["Maria;João;Ana"],
        )

    def test_preserva_aspas_no_texto(self):

        valor = 'Documento "POP-001"'

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"Texto": valor}]
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1][0],
            valor,
        )

    def test_preserva_quebra_de_linha_no_texto(self):

        valor = "Primeira linha\nSegunda linha"

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"Texto": valor}]
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1][0],
            valor,
        )

        self.assertEqual(
            len(linhas),
            2,
        )

    def test_separadores_e_aspas_nao_criam_celulas(self):

        valor = 'Texto";"=1+1'

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"Texto": valor}]
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1],
            [valor],
        )

    def test_colunas_personalizadas(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"Nome": "Maria", "Consultas": 10}],
            colunas=["Consultas", "Nome"],
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[0],
            ["Consultas", "Nome"],
        )

        self.assertEqual(
            linhas[1],
            ["10", "Maria"],
        )

    def test_registros_com_campos_diferentes(self):

        registros = [
            {"Nome": "Maria", "Consultas": 10},
            {"Nome": "Joao", "Logins": 3},
        ]

        conteudo, _, _ = ex.gerar_conteudo_csv(
            registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[0],
            ["Nome", "Consultas", "Logins"],
        )

        self.assertEqual(
            linhas[1],
            ["Maria", "10", ""],
        )

        self.assertEqual(
            linhas[2],
            ["Joao", "", "3"],
        )

    def test_rejeita_campos_extras(self):

        registros = [
            {"Nome": "Maria", "Email": "teste"}
        ]

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.gerar_conteudo_csv(
                registros,
                colunas=["Nome"],
            )

    def test_relatorio_vazio_com_colunas(self):

        conteudo, linhas, colunas = (
            ex.gerar_conteudo_csv(
                [],
                colunas=["Nome", "Consultas"],
            )
        )

        self.assertEqual(linhas, 0)
        self.assertEqual(colunas, 2)

        self.assertEqual(
            ler_csv(conteudo),
            [["Nome", "Consultas"]],
        )

    def test_rejeita_relatorio_vazio_sem_colunas(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.gerar_conteudo_csv([])

    def test_utiliza_quebra_linha_crlf(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"Nome": "Maria"}]
        )

        self.assertIn(
            b"\r\n",
            conteudo,
        )

    def test_utiliza_ponto_e_virgula(self):

        conteudo, _, _ = ex.gerar_conteudo_csv(
            [{"A": 1, "B": 2}]
        )

        texto = conteudo.decode("utf-8-sig")

        self.assertIn(
            '"A";"B"',
            texto,
        )

    def test_preserva_dados_originais(self):

        original = deepcopy(self.registros)

        ex.gerar_conteudo_csv(
            self.registros
        )

        self.assertEqual(
            self.registros,
            original,
        )

    def test_exportacao_com_1205_registros(self):

        registros = [
            {"Indice": indice}
            for indice in range(1205)
        ]

        conteudo, linhas, colunas = (
            ex.gerar_conteudo_csv(registros)
        )

        self.assertEqual(linhas, 1205)
        self.assertEqual(colunas, 1)

        resultado = ler_csv(conteudo)

        self.assertEqual(
            len(resultado),
            1206,
        )

        self.assertEqual(
            resultado[-1],
            ["1204"],
        )

    def test_exportacao_rejeita_limite_excedido(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.gerar_conteudo_csv(
                self.registros,
                limite_linhas=1,
            )


class TestArquivoMetricasCSV(unittest.TestCase):

    def setUp(self):

        self.referencia = datetime(
            2026, 11, 27, 15, 30,
            tzinfo=timezone.utc,
        )

        self.registros = [
            {
                "Nome": "Maria",
                "Consultas": 10,
            },
            {
                "Nome": "João",
                "Consultas": 20,
            },
        ]

    def gerar_arquivo(self, **alteracoes):

        argumentos = {
            "tipo_relatorio": "Usuarios",
            "empresa": "Empresa Teste",
            "periodo": "Ultimos 30 dias",
            "gerado_em": self.referencia,
        }

        argumentos.update(alteracoes)

        return ex.gerar_arquivo_metricas_csv(
            self.registros,
            **argumentos,
        )

    def test_gera_objeto_arquivo(self):

        arquivo = self.gerar_arquivo()

        self.assertIsInstance(
            arquivo,
            ex.ArquivoMetricasCSV,
        )

    def test_nome_arquivo(self):

        arquivo = self.gerar_arquivo()

        self.assertEqual(
            arquivo.nome_arquivo,
            (
                "usuarios_empresa_teste_"
                "ultimos_30_dias_"
                "20261127_153000_utc.csv"
            ),
        )

    def test_quantidade_linhas(self):

        arquivo = self.gerar_arquivo()

        self.assertEqual(
            arquivo.quantidade_linhas,
            2,
        )

    def test_quantidade_colunas(self):

        arquivo = self.gerar_arquivo()

        self.assertEqual(
            arquivo.quantidade_colunas,
            2,
        )

    def test_tamanho_bytes(self):

        arquivo = self.gerar_arquivo()

        self.assertEqual(
            arquivo.tamanho_bytes,
            len(arquivo.conteudo),
        )

    def test_tamanho_kib(self):

        arquivo = self.gerar_arquivo()

        self.assertEqual(
            arquivo.tamanho_kib,
            round(
                len(arquivo.conteudo) / 1024,
                2,
            ),
        )

    def test_possui_registros(self):

        arquivo = self.gerar_arquivo()

        self.assertTrue(
            arquivo.possui_registros
        )

    def test_arquivo_sem_registros(self):

        self.registros = []

        arquivo = self.gerar_arquivo(
            colunas=["Nome", "Consultas"]
        )

        self.assertFalse(
            arquivo.possui_registros
        )

        self.assertEqual(
            arquivo.quantidade_linhas,
            0,
        )

    def test_mime_csv(self):

        arquivo = self.gerar_arquivo()

        self.assertEqual(
            arquivo.mime,
            "text/csv; charset=utf-8",
        )

    def test_preserva_data_geracao(self):

        arquivo = self.gerar_arquivo()

        self.assertEqual(
            arquivo.gerado_em_utc,
            self.referencia,
        )

    def test_metadados_do_arquivo(self):

        arquivo = self.gerar_arquivo()

        dados = ex.metricas_csv_para_dicionario(
            arquivo
        )

        self.assertEqual(
            dados["nome_arquivo"],
            arquivo.nome_arquivo,
        )

        self.assertEqual(
            dados["quantidade_linhas"],
            2,
        )

        self.assertEqual(
            dados["quantidade_colunas"],
            2,
        )

        self.assertEqual(
            dados["codificacao"],
            "utf-8-sig",
        )

        self.assertEqual(
            dados["delimitador"],
            ";",
        )

    def test_metadados_nao_incluem_conteudo_binario(self):

        arquivo = self.gerar_arquivo()

        dados = ex.metricas_csv_para_dicionario(
            arquivo
        )

        self.assertNotIn(
            "conteudo",
            dados,
        )

    def test_metadados_serializaveis_em_json(self):

        arquivo = self.gerar_arquivo()

        dados = ex.metricas_csv_para_dicionario(
            arquivo
        )

        recuperado = json.loads(
            json.dumps(
                dados,
                ensure_ascii=False,
            )
        )

        self.assertEqual(
            recuperado,
            dados,
        )

    def test_rejeita_objeto_arquivo_invalido(self):

        with self.assertRaises(
            ex.ErroExportacaoMetricasIA
        ):

            ex.metricas_csv_para_dicionario(
                object()
            )


class TestCenariosCorporativos(unittest.TestCase):

    def test_relatorio_usuarios(self):

        registros = [

            {
                "Nome": "Maria Silva",
                "Perfil": "Gestor",
                "Ativo": True,
                "Consultas": 100,
                "Taxa de sucesso": 95.5,
            },

            {
                "Nome": "João Santos",
                "Perfil": "Colaborador",
                "Ativo": False,
                "Consultas": 0,
                "Taxa de sucesso": None,
            },
        ]

        conteudo, _, _ = ex.gerar_conteudo_csv(
            registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1],
            [
                "Maria Silva",
                "Gestor",
                "Sim",
                "100",
                "95,5",
            ],
        )

        self.assertEqual(
            linhas[2],
            [
                "João Santos",
                "Colaborador",
                "Não",
                "0",
                "",
            ],
        )

    def test_relatorio_tokens(self):

        registros = [
            {
                "Modelo": "gemini-3.5-flash-lite",
                "Entrada": 779,
                "Saída": 109,
                "Total": 888,
                "Pensamento": None,
                "Cache": None,
            }
        ]

        conteudo, _, _ = ex.gerar_conteudo_csv(
            registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1],
            [
                "gemini-3.5-flash-lite",
                "779",
                "109",
                "888",
                "",
                "",
            ],
        )

    def test_relatorio_financeiro(self):

        registros = [
            {
                "Chamadas": 1,
                "Custo USD": Decimal("0.0005062"),
                "Custo BRL": Decimal("0.00278410"),
                "Cotação": Decimal("5.50"),
            }
        ]

        conteudo, _, _ = ex.gerar_conteudo_csv(
            registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1],
            [
                "1",
                "0,0005062",
                "0,00278410",
                "5,50",
            ],
        )

    def test_relatorio_financeiro_indeterminado(self):

        registros = [
            {
                "Chamadas": 10,
                "Custo conhecido": Decimal("0"),
                "Custo total": None,
                "Cobertura financeira": 0.0,
            }
        ]

        conteudo, _, _ = ex.gerar_conteudo_csv(
            registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1],
            ["10", "0", "", "0,0"],
        )

    def test_relatorio_desempenho(self):

        registros = [
            {
                "Modelo": "gemini-3.5-flash-lite",
                "Chamadas": 1,
                "Tempo médio (s)": 2.598,
                "P95 (s)": 2.598,
                "Dentro da meta (%)": 100.0,
            }
        ]

        conteudo, _, _ = ex.gerar_conteudo_csv(
            registros
        )

        linhas = ler_csv(conteudo)

        self.assertEqual(
            linhas[1],
            [
                "gemini-3.5-flash-lite",
                "1",
                "2,598",
                "2,598",
                "100,0",
            ],
        )


if __name__ == "__main__":
    unittest.main()