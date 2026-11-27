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
import metricas_usuarios as mu
import periodos_metricas as pm

from modelos import Empresa


class TestMetricasUsuariosPeriodos(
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
            nome="Maria",
            email="maria@empresa.com",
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
        *,
        nome,
        email,
        ativo=True,
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            usuario = ca.criar_usuario(
                sessao,
                empresa_id=empresa_id,
                nome=nome,
                email=email,
                perfil="colaborador",
            )

            usuario.ativo = ativo

            sessao.flush()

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
        somente_ativos=False,
    ):
        if empresa_id is None:
            empresa_id = self.empresa_id

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return mu.gerar_metricas_usuarios(
                sessao,
                empresa_id=empresa_id,
                periodo=periodo,
                somente_ativos=somente_ativos,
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

        usuario = self.obter_metricas()[0]

        self.assertEqual(
            usuario.total_consultas,
            2,
        )

        self.assertEqual(
            usuario.periodo.identificador,
            "todo_historico",
        )

    def test_periodo_hoje(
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
            1,
        )

        self.assertEqual(
            usuario.periodo.data_inicio,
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
            1,
        )

    def test_usuario_sem_atividade_no_periodo(
        self,
    ):
        self.registrar_consulta(
            self.referencia
            - timedelta(days=30)
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        resultado = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        usuario = resultado[0]

        self.assertEqual(
            usuario.total_consultas,
            0,
        )

        self.assertEqual(
            usuario.consultas_com_ia,
            0,
        )

        self.assertEqual(
            usuario.consultas_uso_ia_desconhecido,
            0,
        )

        self.assertIsNone(
            usuario.ultima_atividade
        )

    def test_preserva_usuario_sem_nenhum_evento(
        self,
    ):
        outro_usuario = self.criar_usuario(
            self.empresa_id,
            nome="João",
            email="joao@empresa.com",
        )

        self.registrar_consulta(
            self.referencia
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        resultado = {
            item.usuario_id: item
            for item in self.obter_metricas(
                periodo
            )
        }

        self.assertEqual(
            len(resultado),
            2,
        )

        self.assertEqual(
            resultado[
                self.usuario_id
            ].total_consultas,
            1,
        )

        self.assertEqual(
            resultado[
                outro_usuario
            ].total_consultas,
            0,
        )

    def test_ultima_atividade_respeita_periodo(
        self,
    ):
        atividade_1 = (
            self.referencia
            - timedelta(days=1)
        )

        atividade_2 = (
            atividade_1
            + timedelta(hours=1)
        )

        self.registrar_evento(
            atividade_1,
            evento="login",
        )

        self.registrar_evento(
            atividade_2,
            evento="logout",
        )

        self.registrar_evento(
            self.referencia,
            evento="login",
        )

        periodo = self.resolver_periodo(
            "ontem"
        )

        usuario = self.obter_metricas(
            periodo
        )[0]

        ultima = usuario.ultima_atividade

        self.assertIsNotNone(
            ultima
        )

        if ultima.tzinfo is None:
            ultima = ultima.replace(
                tzinfo=timezone.utc
            )

        self.assertEqual(
            ultima,
            atividade_2,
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
            - timedelta(days=15),
            evento="login",
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_logins,
            1,
        )

        self.assertEqual(
            usuario.total_logouts,
            1,
        )

    def test_isolamento_entre_empresas(
        self,
    ):
        outra_empresa = self.criar_empresa(
            "Outra Empresa",
            "outra-empresa",
        )

        outro_usuario = self.criar_usuario(
            outra_empresa,
            nome="Carlos",
            email="carlos@outraempresa.com",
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

        resultado_1 = self.obter_metricas(
            periodo
        )

        resultado_2 = self.obter_metricas(
            periodo,
            empresa_id=outra_empresa,
        )

        self.assertEqual(
            len(resultado_1),
            1,
        )

        self.assertEqual(
            len(resultado_2),
            1,
        )

        self.assertEqual(
            resultado_1[0].usuario_id,
            self.usuario_id,
        )

        self.assertEqual(
            resultado_2[0].usuario_id,
            outro_usuario,
        )

        self.assertEqual(
            resultado_1[0].total_consultas,
            1,
        )

        self.assertEqual(
            resultado_2[0].total_consultas,
            5,
        )

    def test_percentuais_respeitam_periodo(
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

        self.registrar_evento(
            self.referencia,
            evento="erro_consulta",
            consultou_ia=None,
        )

        self.registrar_consulta(
            self.referencia
        )

        self.registrar_consulta(
            self.referencia
            - timedelta(days=30)
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        usuario = self.obter_metricas(
            periodo
        )[0]

        self.assertEqual(
            usuario.total_consultas,
            4,
        )

        self.assertEqual(
            usuario.taxa_sucesso,
            50.0,
        )

        self.assertEqual(
            usuario.taxa_sem_evidencia,
            25.0,
        )

        self.assertEqual(
            usuario.taxa_erros,
            25.0,
        )

        self.assertEqual(
            usuario.taxa_utilizacao_ia,
            50.0,
        )

    def test_filtro_usuarios_ativos_com_periodo(
        self,
    ):
        inativo = self.criar_usuario(
            self.empresa_id,
            nome="João",
            email="joao@empresa.com",
            ativo=False,
        )

        self.registrar_consulta(
            self.referencia,
            usuario_id=inativo,
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        resultado = self.obter_metricas(
            periodo,
            somente_ativos=True,
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].usuario_id,
            self.usuario_id,
        )

        self.assertEqual(
            resultado[0].total_consultas,
            0,
        )

    def test_ordenacao_respeita_periodo(
        self,
    ):
        joao = self.criar_usuario(
            self.empresa_id,
            nome="João",
            email="joao@empresa.com",
        )

        for _ in range(5):
            self.registrar_consulta(
                self.referencia
                - timedelta(days=30)
            )

        self.registrar_consulta(
            self.referencia
        )

        for _ in range(3):
            self.registrar_consulta(
                self.referencia,
                usuario_id=joao,
            )

        periodo = self.resolver_periodo(
            "hoje"
        )

        resultado = self.obter_metricas(
            periodo
        )

        self.assertEqual(
            resultado[0].usuario_id,
            joao,
        )

        self.assertEqual(
            resultado[0].total_consultas,
            3,
        )

        self.assertEqual(
            resultado[1].usuario_id,
            self.usuario_id,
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

        usuario = self.obter_metricas(
            periodo
        )[0]

        resultado = (
            mu.metricas_usuario_para_dicionario(
                usuario
            )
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

    def test_metricas_usuarios_coincidem_com_empresa(
        self,
    ):
        joao = self.criar_usuario(
            self.empresa_id,
            nome="João",
            email="joao@empresa.com",
        )

        self.registrar_consulta(
            self.referencia
        )

        self.registrar_consulta(
            self.referencia,
            usuario_id=joao,
        )

        self.registrar_evento(
            self.referencia,
            evento="consulta_sem_evidencia",
            consultou_ia=False,
        )

        self.registrar_consulta(
            self.referencia
            - timedelta(days=30)
        )

        periodo = self.resolver_periodo(
            "hoje"
        )

        usuarios = self.obter_metricas(
            periodo
        )

        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            empresa = mc.gerar_metricas_empresa(
                sessao,
                empresa_id=self.empresa_id,
                periodo=periodo,
            )

        self.assertEqual(
            sum(
                item.total_consultas
                for item in usuarios
            ),
            empresa.total_consultas,
        )

        self.assertEqual(
            sum(
                item.consultas_com_ia
                for item in usuarios
            ),
            empresa.consultas_com_ia,
        )

        self.assertEqual(
            sum(
                item.consultas_sem_evidencia
                for item in usuarios
            ),
            empresa.consultas_sem_evidencia,
        )


if __name__ == "__main__":
    unittest.main()