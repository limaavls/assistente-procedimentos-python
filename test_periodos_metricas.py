import unittest

from datetime import (
    date,
    datetime,
    timedelta,
    timezone,
)

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    MetaData,
    Table,
    create_engine,
    select,
)

import periodos_metricas as pm


class TestPeriodosMetricas(unittest.TestCase):

    def setUp(self):
        self.referencia = datetime(
            2026,
            11,
            26,
            18,
            0,
            tzinfo=timezone.utc,
        )

    def resolver(self, identificador, **kwargs):
        return pm.resolver_periodo(
            identificador,
            referencia=self.referencia,
            **kwargs,
        )

    def test_identificador_valido(self):
        self.assertEqual(
            pm.validar_identificador_periodo("hoje"),
            "hoje",
        )

    def test_normaliza_identificador(self):
        self.assertEqual(
            pm.validar_identificador_periodo(" HOJE "),
            "hoje",
        )

    def test_rejeita_identificador_invalido(self):
        with self.assertRaises(
            pm.ErroPeriodoMetricas
        ):
            pm.validar_identificador_periodo(
                "periodo_inexistente"
            )

    def test_rejeita_identificador_tipo_invalido(self):
        with self.assertRaises(
            pm.ErroPeriodoMetricas
        ):
            pm.validar_identificador_periodo(123)

    def test_periodo_hoje(self):
        periodo = self.resolver("hoje")

        self.assertEqual(
            periodo.data_inicio,
            date(2026, 11, 26),
        )

        self.assertEqual(
            periodo.data_fim,
            date(2026, 11, 26),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            1,
        )

    def test_periodo_ontem(self):
        periodo = self.resolver("ontem")

        self.assertEqual(
            periodo.data_inicio,
            date(2026, 11, 25),
        )

        self.assertEqual(
            periodo.data_fim,
            date(2026, 11, 25),
        )

    def test_ultimos_7_dias(self):
        periodo = self.resolver(
            "ultimos_7_dias"
        )

        self.assertEqual(
            periodo.data_inicio,
            date(2026, 11, 20),
        )

        self.assertEqual(
            periodo.data_fim,
            date(2026, 11, 26),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            7,
        )

    def test_ultimos_30_dias(self):
        periodo = self.resolver(
            "ultimos_30_dias"
        )

        self.assertEqual(
            periodo.data_inicio,
            date(2026, 10, 28),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            30,
        )

    def test_ultimos_90_dias(self):
        periodo = self.resolver(
            "ultimos_90_dias"
        )

        self.assertEqual(
            periodo.data_inicio,
            date(2026, 8, 29),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            90,
        )

    def test_mes_atual(self):
        periodo = self.resolver(
            "mes_atual"
        )

        self.assertEqual(
            periodo.data_inicio,
            date(2026, 11, 1),
        )

        self.assertEqual(
            periodo.data_fim,
            date(2026, 11, 26),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            26,
        )

    def test_mes_anterior(self):
        periodo = self.resolver(
            "mes_anterior"
        )

        self.assertEqual(
            periodo.data_inicio,
            date(2026, 10, 1),
        )

        self.assertEqual(
            periodo.data_fim,
            date(2026, 10, 31),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            31,
        )

    def test_mes_anterior_na_virada_do_ano(self):
        referencia = datetime(
            2026,
            1,
            10,
            12,
            0,
            tzinfo=timezone.utc,
        )

        periodo = pm.resolver_periodo(
            "mes_anterior",
            referencia=referencia,
        )

        self.assertEqual(
            periodo.data_inicio,
            date(2025, 12, 1),
        )

        self.assertEqual(
            periodo.data_fim,
            date(2025, 12, 31),
        )

    def test_mes_anterior_ano_bissexto(self):
        referencia = datetime(
            2028,
            3,
            10,
            12,
            0,
            tzinfo=timezone.utc,
        )

        periodo = pm.resolver_periodo(
            "mes_anterior",
            referencia=referencia,
        )

        self.assertEqual(
            periodo.data_inicio,
            date(2028, 2, 1),
        )

        self.assertEqual(
            periodo.data_fim,
            date(2028, 2, 29),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            29,
        )

    def test_mes_anterior_ano_nao_bissexto(self):
        referencia = datetime(
            2026,
            3,
            10,
            12,
            0,
            tzinfo=timezone.utc,
        )

        periodo = pm.resolver_periodo(
            "mes_anterior",
            referencia=referencia,
        )

        self.assertEqual(
            periodo.data_fim,
            date(2026, 2, 28),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            28,
        )

    def test_periodo_personalizado(self):
        periodo = self.resolver(
            "personalizado",
            data_inicio=date(2026, 11, 1),
            data_fim=date(2026, 11, 15),
        )

        self.assertEqual(
            periodo.quantidade_dias,
            15,
        )

        self.assertTrue(
            periodo.possui_limite
        )

    def test_personalizado_sem_datas(self):
        with self.assertRaisesRegex(
            pm.ErroPeriodoMetricas,
            "Informe as datas",
        ):
            self.resolver(
                "personalizado"
            )

    def test_personalizado_com_datas_invertidas(self):
        with self.assertRaisesRegex(
            pm.ErroPeriodoMetricas,
            "posterior",
        ):
            self.resolver(
                "personalizado",
                data_inicio=date(2026, 11, 20),
                data_fim=date(2026, 11, 10),
            )

    def test_rejeita_datas_tipo_invalido(self):
        with self.assertRaises(
            pm.ErroPeriodoMetricas
        ):
            pm.validar_datas(
                "2026-11-01",
                "2026-11-30",
            )

    def test_rejeita_datetime_no_lugar_de_date(self):
        with self.assertRaises(
            pm.ErroPeriodoMetricas
        ):
            pm.validar_datas(
                self.referencia,
                date(2026, 11, 30),
            )

    def test_todo_historico(self):
        periodo = self.resolver(
            "todo_historico"
        )

        self.assertIsNone(
            periodo.data_inicio
        )

        self.assertIsNone(
            periodo.data_fim
        )

        self.assertIsNone(
            periodo.inicio_utc
        )

        self.assertIsNone(
            periodo.fim_utc
        )

        self.assertIsNone(
            periodo.quantidade_dias
        )

        self.assertFalse(
            periodo.possui_limite
        )

    def test_converte_inicio_para_utc(self):
        resultado = pm.converter_inicio_para_utc(
            date(2026, 11, 26)
        )

        self.assertEqual(
            resultado,
            datetime(
                2026,
                11,
                26,
                3,
                0,
                tzinfo=timezone.utc,
            ),
        )

    def test_converte_fim_para_utc(self):
        resultado = pm.converter_fim_para_utc(
            date(2026, 11, 26)
        )

        self.assertEqual(
            resultado,
            datetime(
                2026,
                11,
                27,
                3,
                0,
                tzinfo=timezone.utc,
            ),
        )

    def test_data_local_diferente_da_data_utc(self):
        referencia = datetime(
            2026,
            11,
            27,
            1,
            30,
            tzinfo=timezone.utc,
        )

        resultado = pm.obter_data_atual(
            referencia=referencia
        )

        self.assertEqual(
            resultado,
            date(2026, 11, 26),
        )

    def test_rejeita_referencia_sem_fuso(self):
        referencia = datetime(
            2026,
            11,
            26,
            10,
            0,
        )

        with self.assertRaisesRegex(
            pm.ErroPeriodoMetricas,
            "fuso horário",
        ):
            pm.obter_data_atual(
                referencia=referencia
            )

    def test_fuso_horario_personalizado(self):
        fuso = timezone(
            timedelta(hours=2)
        )

        periodo = self.resolver(
            "hoje",
            fuso=fuso,
        )

        self.assertEqual(
            periodo.inicio_utc,
            datetime(
                2026,
                11,
                25,
                22,
                0,
                tzinfo=timezone.utc,
            ),
        )

    def test_periodo_para_dicionario(self):
        periodo = self.resolver(
            "ultimos_7_dias"
        )

        resultado = pm.periodo_para_dicionario(
            periodo
        )

        self.assertEqual(
            resultado["identificador"],
            "ultimos_7_dias",
        )

        self.assertEqual(
            resultado["rotulo"],
            "Últimos 7 dias",
        )

        self.assertEqual(
            resultado["data_inicio"],
            "2026-11-20",
        )

        self.assertEqual(
            resultado["data_fim"],
            "2026-11-26",
        )

        self.assertEqual(
            resultado["quantidade_dias"],
            7,
        )

        self.assertTrue(
            resultado["possui_limite"]
        )

    def test_dicionario_todo_historico(self):
        periodo = self.resolver(
            "todo_historico"
        )

        resultado = pm.periodo_para_dicionario(
            periodo
        )

        self.assertIsNone(
            resultado["inicio_utc"]
        )

        self.assertIsNone(
            resultado["fim_utc"]
        )

        self.assertFalse(
            resultado["possui_limite"]
        )

    def test_filtro_sql_rejeita_periodo_invalido(self):
        with self.assertRaisesRegex(
            pm.ErroPeriodoMetricas,
            "Objeto de período inválido",
        ):
            pm.criar_filtro_sql(
                None,
                "hoje",
            )

    def criar_banco_teste(self):
        engine = create_engine(
            "sqlite:///:memory:"
        )

        self.addCleanup(
            engine.dispose
        )

        metadata = MetaData()

        eventos = Table(
            "eventos_teste",
            metadata,
            Column(
                "id",
                Integer,
                primary_key=True,
            ),
            Column(
                "data_evento",
                DateTime(timezone=True),
                nullable=False,
            ),
        )

        metadata.create_all(engine)

        return engine, eventos

    def test_filtro_sql_respeita_limites(self):
        engine, eventos = (
            self.criar_banco_teste()
        )

        periodo = self.resolver("hoje")

        datas = [
            periodo.inicio_utc
            - timedelta(seconds=1),

            periodo.inicio_utc,

            periodo.inicio_utc
            + timedelta(hours=5),

            periodo.fim_utc
            - timedelta(microseconds=1),

            periodo.fim_utc,
        ]

        with engine.begin() as conexao:
            conexao.execute(
                eventos.insert(),
                [
                    {
                        "id": indice + 1,
                        "data_evento": data,
                    }
                    for indice, data
                    in enumerate(datas)
                ],
            )

            consulta = (
                select(eventos.c.id)
                .where(
                    pm.criar_filtro_sql(
                        eventos.c.data_evento,
                        periodo,
                    )
                )
                .order_by(eventos.c.id)
            )

            resultado = (
                conexao.execute(consulta)
                .scalars()
                .all()
            )

        self.assertEqual(
            resultado,
            [2, 3, 4],
        )

    def test_filtro_sql_todo_historico(self):
        engine, eventos = (
            self.criar_banco_teste()
        )

        periodo = self.resolver(
            "todo_historico"
        )

        with engine.begin() as conexao:
            conexao.execute(
                eventos.insert(),
                [
                    {
                        "id": 1,
                        "data_evento": datetime(
                            2025,
                            1,
                            1,
                            tzinfo=timezone.utc,
                        ),
                    },
                    {
                        "id": 2,
                        "data_evento": datetime(
                            2026,
                            11,
                            26,
                            tzinfo=timezone.utc,
                        ),
                    },
                ],
            )

            consulta = (
                select(eventos.c.id)
                .where(
                    pm.criar_filtro_sql(
                        eventos.c.data_evento,
                        periodo,
                    )
                )
                .order_by(eventos.c.id)
            )

            resultado = (
                conexao.execute(consulta)
                .scalars()
                .all()
            )

        self.assertEqual(
            resultado,
            [1, 2],
        )

    def test_periodos_consecutivos_nao_sobrepoem(self):
        ontem = self.resolver("ontem")
        hoje = self.resolver("hoje")

        self.assertEqual(
            ontem.fim_utc,
            hoje.inicio_utc,
        )


if __name__ == "__main__":
    unittest.main()