import unittest
from datetime import (
    date,
    datetime,
    timedelta,
    timezone,
)

import auditoria
import banco
import controle_acesso as ca
import metricas_corporativas as mc
import periodos_metricas as pm

from modelos import Empresa


class TestMetricasCorporativasPeriodos(
    unittest.TestCase
):

    def setUp(self):
        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(self.engine)

        self.fabrica = banco.criar_fabrica_sessoes(
            self.engine
        )

        self.referencia = datetime(
            2026,
            11,
            26,
            18,
            0,
            tzinfo=timezone.utc,
        )

        self.empresa_id = self.criar_empresa(
            "Empresa Teste",
            "empresa-teste",
        )

        self.usuario_id = self.criar_usuario(
            self.empresa_id,
            "maria@empresa.com",
        )

    def tearDown(self):
        self.engine.dispose()

    def criar_empresa(
        self,
        nome,
        slug,
    ):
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
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa_id,
                nome="Usuário Teste",
                email=email,
                perfil="colaborador",
            )

            return usuario.id

    def registrar_evento(
        self,
        data,
        evento="consulta",
        empresa_id=None,
        usuario_id=None,
        **kwargs,
    ):
        if empresa_id is None:
            empresa_id = self.empresa_id

        if usuario_id is None:
            usuario_id = self.usuario_id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            registro = auditoria.registrar_evento(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                evento=evento,
                **kwargs,
            )

            registro.criado_em_utc = data

            sessao.flush()

    def resolver_periodo(
        self,
        identificador,
        **kwargs,
    ):
        return pm.resolver_periodo(
            identificador,
            referencia=self.referencia,
            **kwargs,
        )

    def obter_metricas(
        self,
        periodo=None,
        empresa_id=None,
    ):
        if empresa_id is None:
            empresa_id = self.empresa_id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return mc.gerar_metricas_empresa(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
            )

    def registrar_consulta(
        self,
        data,
        **kwargs,
    ):
        self.registrar_evento(
            data,
            evento="consulta",
            status_resposta="respondida",
            consultou_ia=True,
            **kwargs,
        )

    def test_periodo_padrao_considera_todo_historico(
        self,
    ):
        self.registrar_consulta(
            self.referencia
            - timedelta(days=120)
        )

        self.registrar_consulta(
            self.referencia
        )

        metricas = self.obter_metricas()

        self.assertEqual(
            metricas.total_consultas,
            2,
        )

        self.assertEqual(
            metricas.periodo.identificador,
            "todo_historico",
        )

    def test_periodo_hoje_exclui_eventos_antigos(
        self,
    ):
        self.registrar_consulta(
            self.referencia
            - timedelta(days=1)
        )

        self.registrar_consulta(
            self.referencia
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

    def test_periodo_ontem(
        self,
    ):
        self.registrar_consulta(
            self.referencia
            - timedelta(days=1)
        )

        self.registrar_consulta(
            self.referencia
        )

        periodo = self.resolver_periodo(
            "ontem"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

        self.assertEqual(
            metricas.periodo.data_inicio,
            date(2026, 11, 25),
        )

    def test_ultimos_7_dias(
        self,
    ):
        for dias in (0, 2, 6, 7, 15):
            self.registrar_consulta(
                self.referencia
                - timedelta(days=dias)
            )

        periodo = self.resolver_periodo(
            "ultimos_7_dias"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            3,
        )

    def test_ultimos_30_dias(
        self,
    ):
        for dias in (0, 10, 29, 30, 60):
            self.registrar_consulta(
                self.referencia
                - timedelta(days=dias)
            )

        periodo = self.resolver_periodo(
            "ultimos_30_dias"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            3,
        )

    def test_ultimos_90_dias(
        self,
    ):
        for dias in (0, 30, 89, 90, 120):
            self.registrar_consulta(
                self.referencia
                - timedelta(days=dias)
            )

        periodo = self.resolver_periodo(
            "ultimos_90_dias"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            3,
        )

    def test_periodo_personalizado(
        self,
    ):
        for dia in (1, 5, 10, 15, 20):
            self.registrar_consulta(
                datetime(
                    2026,
                    11,
                    dia,
                    15,
                    0,
                    tzinfo=timezone.utc,
                )
            )

        periodo = self.resolver_periodo(
            "personalizado",
            data_inicio=date(2026, 11, 5),
            data_fim=date(2026, 11, 15),
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            3,
        )

    def test_limite_inicial_inclusivo(
        self,
    ):
        periodo = self.resolver_periodo(
            "hoje"
        )

        self.registrar_consulta(
            periodo.inicio_utc
            - timedelta(microseconds=1)
        )

        self.registrar_consulta(
            periodo.inicio_utc
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

    def test_limite_final_exclusivo(
        self,
    ):
        periodo = self.resolver_periodo(
            "hoje"
        )

        self.registrar_consulta(
            periodo.fim_utc
            - timedelta(microseconds=1)
        )

        self.registrar_consulta(
            periodo.fim_utc
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

    def test_periodo_sem_eventos(
        self,
    ):
        self.registrar_consulta(
            self.referencia
            - timedelta(days=30)
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_eventos,
            0,
        )

        self.assertEqual(
            metricas.total_consultas,
            0,
        )

        self.assertEqual(
            metricas.usuarios_ativos,
            0,
        )

        self.assertEqual(
            metricas.taxa_sucesso,
            0.0,
        )

    def test_isolamento_entre_empresas_no_periodo(
        self,
    ):
        outra_empresa = self.criar_empresa(
            "Outra Empresa",
            "outra-empresa",
        )

        outro_usuario = self.criar_usuario(
            outra_empresa,
            "usuario@outraempresa.com",
        )

        self.registrar_consulta(
            self.referencia
        )

        for _ in range(5):
            self.registrar_consulta(
                self.referencia,
                empresa_id=outra_empresa,
                usuario_id=outro_usuario,
            )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo
        )

        metricas_outra = self.obter_metricas(
            periodo,
            empresa_id=outra_empresa,
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

        self.assertEqual(
            metricas_outra.total_consultas,
            5,
        )

    def test_percentuais_consideram_somente_periodo(
        self,
    ):
        self.registrar_consulta(
            self.referencia
        )

        self.registrar_evento(
            self.referencia,
            evento="consulta_sem_evidencia",
            status_resposta="sem_evidencia",
            consultou_ia=False,
        )

        self.registrar_consulta(
            self.referencia
            - timedelta(days=30)
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_consultas,
            2,
        )

        self.assertEqual(
            metricas.taxa_sucesso,
            50.0,
        )

        self.assertEqual(
            metricas.taxa_sem_evidencia,
            50.0,
        )

        self.assertEqual(
            metricas.taxa_utilizacao_ia,
            50.0,
        )

    def test_logins_e_logouts_respeitam_periodo(
        self,
    ):
        self.registrar_evento(
            self.referencia,
            evento="login",
        )

        self.registrar_evento(
            self.referencia,
            evento="logout",
        )

        self.registrar_evento(
            self.referencia
            - timedelta(days=10),
            evento="login",
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.total_logins,
            1,
        )

        self.assertEqual(
            metricas.total_logouts,
            1,
        )

        self.assertEqual(
            metricas.total_eventos,
            2,
        )

    def test_usuarios_ativos_respeitam_periodo(
        self,
    ):
        outro_usuario = self.criar_usuario(
            self.empresa_id,
            "joao@empresa.com",
        )

        self.registrar_consulta(
            self.referencia
        )

        self.registrar_consulta(
            self.referencia
            - timedelta(days=30),
            usuario_id=outro_usuario,
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        metricas = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            metricas.usuarios_ativos,
            1,
        )

    def test_rejeita_periodo_invalido(
        self,
    ):
        with self.assertRaisesRegex(
            mc.ErroMetricasCorporativas,
            "Período de métricas inválido",
        ):
            self.obter_metricas(
                "ultimos_7_dias"
            )

    def test_dicionario_preserva_periodo(
        self,
    ):
        periodo = self.resolver_periodo(
            "ultimos_7_dias"
        )

        metricas = self.obter_metricas(
            periodo
        )

        resultado = mc.metricas_para_dicionario(
            metricas
        )

        self.assertEqual(
            resultado["periodo"]["identificador"],
            "ultimos_7_dias",
        )

        self.assertEqual(
            resultado["periodo"]["quantidade_dias"],
            7,
        )

        self.assertEqual(
            resultado["periodo"]["data_inicio"],
            "2026-11-20",
        )

        self.assertEqual(
            resultado["periodo"]["data_fim"],
            "2026-11-26",
        )


if __name__ == "__main__":
    unittest.main()