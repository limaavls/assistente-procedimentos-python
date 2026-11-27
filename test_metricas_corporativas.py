import unittest

import auditoria
import banco
import controle_acesso as ca
import metricas_corporativas as mc

from modelos import Empresa


class TestMetricasCorporativas(unittest.TestCase):

    def setUp(self):
        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(
            self.engine
        )

        self.fabrica = banco.criar_fabrica_sessoes(
            self.engine
        )

    def tearDown(self):
        self.engine.dispose()

    def criar_empresa(
        self,
        nome="Empresa Teste",
        slug="empresa-teste",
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

            empresa_id = empresa.id

        return empresa_id

    def criar_usuario(
        self,
        empresa_id,
        nome="Maria",
        email="maria@empresa.com",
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

            usuario_id = usuario.id

        return usuario_id

    def registrar_evento(
        self,
        empresa_id,
        usuario_id,
        evento,
        **kwargs,
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            auditoria.registrar_evento(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                evento=evento,
                **kwargs,
            )

    def obter_metricas(
        self,
        empresa_id,
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return mc.gerar_metricas_empresa(
                sessao,
                empresa_id=empresa_id,
            )

    def test_percentual_normal(self):
        self.assertEqual(
            mc.calcular_percentual(1, 4),
            25.0,
        )

    def test_percentual_com_arredondamento(self):
        self.assertEqual(
            mc.calcular_percentual(1, 3),
            33.33,
        )

    def test_percentual_com_total_zero(self):
        self.assertEqual(
            mc.calcular_percentual(0, 0),
            0.0,
        )

    def test_empresa_inexistente(self):
        with self.assertRaisesRegex(
            mc.ErroMetricasCorporativas,
            "Empresa não encontrada",
        ):
            self.obter_metricas(
                "empresa-inexistente"
            )

    def test_empresa_id_vazio(self):
        with self.assertRaisesRegex(
            mc.ErroMetricasCorporativas,
            "obrigatório",
        ):
            self.obter_metricas("   ")

    def test_empresa_sem_eventos(self):
        empresa_id = self.criar_empresa()

        metricas = self.obter_metricas(
            empresa_id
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

    def test_contabiliza_login_logout(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "login",
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "logout",
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.total_eventos,
            2,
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
            metricas.total_consultas,
            0,
        )

        self.assertEqual(
            metricas.usuarios_ativos,
            0,
        )

    def test_contabiliza_consulta_respondida(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "consulta",
            pergunta="Qual procedimento?",
            modo_busca="hibrida",
            status_resposta="respondida",
            consultou_ia=True,
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

        self.assertEqual(
            metricas.consultas_respondidas,
            1,
        )

        self.assertEqual(
            metricas.consultas_com_ia,
            1,
        )

        self.assertEqual(
            metricas.taxa_sucesso,
            100.0,
        )

    def test_contabiliza_consulta_sem_evidencia(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "consulta_sem_evidencia",
            pergunta="Informação inexistente",
            modo_busca="palavras",
            status_resposta="sem_evidencia",
            consultou_ia=False,
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

        self.assertEqual(
            metricas.consultas_sem_evidencia,
            1,
        )

        self.assertEqual(
            metricas.consultas_sem_ia,
            1,
        )

        self.assertEqual(
            metricas.taxa_sem_evidencia,
            100.0,
        )

    def test_contabiliza_erro_consulta(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "erro_consulta",
            detalhes="Erro fictício.",
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

        self.assertEqual(
            metricas.erros_consulta,
            1,
        )

        self.assertEqual(
            metricas.taxa_erros,
            100.0,
        )

    def test_uso_ia_desconhecido(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "erro_consulta",
            consultou_ia=None,
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.consultas_uso_ia_desconhecido,
            1,
        )

        self.assertEqual(
            metricas.consultas_com_ia,
            0,
        )

        self.assertEqual(
            metricas.consultas_sem_ia,
            0,
        )

    def test_usuario_ativo_nao_e_duplicado(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        for _ in range(3):
            self.registrar_evento(
                empresa_id,
                usuario_id,
                "consulta",
                status_resposta="respondida",
                consultou_ia=True,
            )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.total_consultas,
            3,
        )

        self.assertEqual(
            metricas.usuarios_ativos,
            1,
        )

    def test_contabiliza_diferentes_usuarios(self):
        empresa_id = self.criar_empresa()

        usuario_1 = self.criar_usuario(
            empresa_id,
            nome="Maria",
            email="maria@empresa.com",
        )

        usuario_2 = self.criar_usuario(
            empresa_id,
            nome="João",
            email="joao@empresa.com",
        )

        for usuario_id in (
            usuario_1,
            usuario_2,
        ):
            self.registrar_evento(
                empresa_id,
                usuario_id,
                "consulta",
                status_resposta="respondida",
                consultou_ia=True,
            )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.usuarios_ativos,
            2,
        )

        self.assertEqual(
            metricas.total_consultas,
            2,
        )

    def test_isolamento_metricas_entre_empresas(self):
        empresa_1 = self.criar_empresa(
            nome="Empresa Um",
            slug="empresa-um",
        )

        empresa_2 = self.criar_empresa(
            nome="Empresa Dois",
            slug="empresa-dois",
        )

        usuario_1 = self.criar_usuario(
            empresa_1,
            email="usuario@empresa1.com",
        )

        usuario_2 = self.criar_usuario(
            empresa_2,
            email="usuario@empresa2.com",
        )

        self.registrar_evento(
            empresa_1,
            usuario_1,
            "consulta",
            status_resposta="respondida",
            consultou_ia=True,
        )

        for _ in range(5):
            self.registrar_evento(
                empresa_2,
                usuario_2,
                "consulta",
                status_resposta="respondida",
                consultou_ia=True,
            )

        metricas_1 = self.obter_metricas(
            empresa_1
        )

        metricas_2 = self.obter_metricas(
            empresa_2
        )

        self.assertEqual(
            metricas_1.total_consultas,
            1,
        )

        self.assertEqual(
            metricas_2.total_consultas,
            5,
        )

        self.assertEqual(
            metricas_1.total_eventos,
            1,
        )

        self.assertEqual(
            metricas_2.total_eventos,
            5,
        )

    def test_calculo_consolidado_das_metricas(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "login",
        )

        for _ in range(2):
            self.registrar_evento(
                empresa_id,
                usuario_id,
                "consulta",
                status_resposta="respondida",
                consultou_ia=True,
            )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "consulta_sem_evidencia",
            status_resposta="sem_evidencia",
            consultou_ia=False,
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "erro_consulta",
            consultou_ia=None,
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "logout",
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.total_eventos,
            6,
        )

        self.assertEqual(
            metricas.total_consultas,
            4,
        )

        self.assertEqual(
            metricas.consultas_respondidas,
            2,
        )

        self.assertEqual(
            metricas.consultas_sem_evidencia,
            1,
        )

        self.assertEqual(
            metricas.erros_consulta,
            1,
        )

        self.assertEqual(
            metricas.consultas_com_ia,
            2,
        )

        self.assertEqual(
            metricas.consultas_sem_ia,
            1,
        )

        self.assertEqual(
            metricas.consultas_uso_ia_desconhecido,
            1,
        )

        self.assertEqual(
            metricas.usuarios_ativos,
            1,
        )

        self.assertEqual(
            metricas.taxa_sucesso,
            50.0,
        )

        self.assertEqual(
            metricas.taxa_sem_evidencia,
            25.0,
        )

        self.assertEqual(
            metricas.taxa_erros,
            25.0,
        )

        self.assertEqual(
            metricas.taxa_utilizacao_ia,
            50.0,
        )

    def test_consulta_sem_status_nao_conta_como_sucesso(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "consulta",
            status_resposta=None,
            consultou_ia=True,
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            metricas.total_consultas,
            1,
        )

        self.assertEqual(
            metricas.consultas_respondidas,
            0,
        )

        self.assertEqual(
            metricas.taxa_sucesso,
            0.0,
        )

    def test_conversao_metricas_para_dicionario(self):
        metricas = mc.MetricasEmpresa(
            empresa_id="empresa-teste",
            total_consultas=4,
            consultas_respondidas=3,
            consultas_com_ia=3,
        )

        resultado = mc.metricas_para_dicionario(
            metricas
        )

        self.assertEqual(
            resultado["empresa_id"],
            "empresa-teste",
        )

        self.assertEqual(
            resultado["total_consultas"],
            4,
        )

        self.assertEqual(
            resultado["consultas_respondidas"],
            3,
        )

        self.assertEqual(
            resultado["taxa_sucesso"],
            75.0,
        )

        self.assertEqual(
            resultado["taxa_utilizacao_ia"],
            75.0,
        )


if __name__ == "__main__":
    unittest.main()