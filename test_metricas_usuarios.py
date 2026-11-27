import unittest
from datetime import datetime, timezone

import auditoria
import banco
import controle_acesso as ca
import metricas_usuarios as mu

from metricas_corporativas import (
    ErroMetricasCorporativas,
)
from modelos import Empresa


class TestMetricasUsuarios(unittest.TestCase):

    def setUp(self):
        self.engine = banco.criar_engine_banco(
            "sqlite:///:memory:"
        )

        banco.criar_tabelas(self.engine)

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

            return empresa.id

    def criar_usuario(
        self,
        empresa_id,
        nome="Maria",
        email="maria@empresa.com",
        perfil="colaborador",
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
                perfil=perfil,
            )

            usuario.ativo = ativo

            sessao.flush()

            return usuario.id

    def registrar_evento(
        self,
        empresa_id,
        usuario_id,
        evento,
        data=None,
        **kwargs,
    ):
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

            if data is not None:
                registro.criado_em_utc = data

                sessao.flush()

    def obter_metricas(
        self,
        empresa_id,
        somente_ativos=False,
    ):
        with banco.abrir_sessao(
            self.fabrica
        ) as sessao:

            return mu.gerar_metricas_usuarios(
                sessao,
                empresa_id=empresa_id,
                somente_ativos=somente_ativos,
            )

    def test_empresa_inexistente(self):
        with self.assertRaisesRegex(
            ErroMetricasCorporativas,
            "Empresa não encontrada",
        ):
            self.obter_metricas(
                "empresa-inexistente"
            )

    def test_empresa_sem_usuarios(self):
        empresa_id = self.criar_empresa()

        resultado = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            resultado,
            (),
        )

    def test_usuario_sem_atividade(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        resultado = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        usuario = resultado[0]

        self.assertEqual(
            usuario.usuario_id,
            usuario_id,
        )

        self.assertEqual(
            usuario.total_consultas,
            0,
        )

        self.assertEqual(
            usuario.total_logins,
            0,
        )

        self.assertEqual(
            usuario.consultas_uso_ia_desconhecido,
            0,
        )

        self.assertIsNone(
            usuario.ultima_atividade
        )

        self.assertEqual(
            usuario.taxa_sucesso,
            0.0,
        )

    def test_preserva_dados_do_usuario(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id,
            nome="João",
            email="joao@empresa.com",
            perfil="gestor",
        )

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        self.assertEqual(
            usuario.usuario_id,
            usuario_id,
        )

        self.assertEqual(
            usuario.empresa_id,
            empresa_id,
        )

        self.assertEqual(
            usuario.nome,
            "João",
        )

        self.assertEqual(
            usuario.email,
            "joao@empresa.com",
        )

        self.assertEqual(
            usuario.perfil,
            "gestor",
        )

        self.assertTrue(usuario.ativo)

    def test_contabiliza_consultas_respondidas(self):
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

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        self.assertEqual(
            usuario.total_consultas,
            3,
        )

        self.assertEqual(
            usuario.consultas_respondidas,
            3,
        )

        self.assertEqual(
            usuario.consultas_com_ia,
            3,
        )

        self.assertEqual(
            usuario.taxa_sucesso,
            100.0,
        )

    def test_contabiliza_sem_evidencia(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "consulta_sem_evidencia",
            status_resposta="sem_evidencia",
            consultou_ia=False,
        )

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        self.assertEqual(
            usuario.total_consultas,
            1,
        )

        self.assertEqual(
            usuario.consultas_sem_evidencia,
            1,
        )

        self.assertEqual(
            usuario.consultas_sem_ia,
            1,
        )

        self.assertEqual(
            usuario.taxa_sem_evidencia,
            100.0,
        )

    def test_contabiliza_erros(self):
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

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        self.assertEqual(
            usuario.total_consultas,
            1,
        )

        self.assertEqual(
            usuario.erros_consulta,
            1,
        )

        self.assertEqual(
            usuario.taxa_erros,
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

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        self.assertEqual(
            usuario.consultas_uso_ia_desconhecido,
            1,
        )

        self.assertEqual(
            usuario.consultas_com_ia,
            0,
        )

        self.assertEqual(
            usuario.consultas_sem_ia,
            0,
        )

    def test_contabiliza_login_logout(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        for _ in range(2):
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

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        self.assertEqual(
            usuario.total_logins,
            2,
        )

        self.assertEqual(
            usuario.total_logouts,
            1,
        )

        self.assertEqual(
            usuario.total_consultas,
            0,
        )

    def test_ultima_atividade(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id
        )

        primeira_data = datetime(
            2026,
            11,
            20,
            10,
            0,
            tzinfo=timezone.utc,
        )

        ultima_data = datetime(
            2026,
            11,
            21,
            15,
            30,
            tzinfo=timezone.utc,
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "login",
            data=primeira_data,
        )

        self.registrar_evento(
            empresa_id,
            usuario_id,
            "logout",
            data=ultima_data,
        )

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        atividade = usuario.ultima_atividade

        self.assertIsNotNone(
            atividade
        )

        if atividade.tzinfo is None:
            atividade = atividade.replace(
                tzinfo=timezone.utc
            )

        self.assertEqual(
            atividade,
            ultima_data,
        )

    def test_metricas_independentes_por_usuario(self):
        empresa_id = self.criar_empresa()

        maria = self.criar_usuario(
            empresa_id,
            nome="Maria",
            email="maria@empresa.com",
        )

        joao = self.criar_usuario(
            empresa_id,
            nome="João",
            email="joao@empresa.com",
        )

        for _ in range(3):
            self.registrar_evento(
                empresa_id,
                maria,
                "consulta",
                status_resposta="respondida",
                consultou_ia=True,
            )

        self.registrar_evento(
            empresa_id,
            joao,
            "consulta_sem_evidencia",
            status_resposta="sem_evidencia",
            consultou_ia=False,
        )

        resultado = {
            item.usuario_id: item
            for item in self.obter_metricas(
                empresa_id
            )
        }

        self.assertEqual(
            resultado[maria].total_consultas,
            3,
        )

        self.assertEqual(
            resultado[joao].total_consultas,
            1,
        )

        self.assertEqual(
            resultado[maria].taxa_sucesso,
            100.0,
        )

        self.assertEqual(
            resultado[joao].taxa_sucesso,
            0.0,
        )

    def test_isolamento_entre_empresas(self):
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

        resultado_1 = self.obter_metricas(
            empresa_1
        )

        resultado_2 = self.obter_metricas(
            empresa_2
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
            usuario_1,
        )

        self.assertEqual(
            resultado_2[0].usuario_id,
            usuario_2,
        )

        self.assertEqual(
            resultado_1[0].total_consultas,
            1,
        )

        self.assertEqual(
            resultado_2[0].total_consultas,
            5,
        )

    def test_inclui_usuarios_inativos_por_padrao(self):
        empresa_id = self.criar_empresa()

        usuario_id = self.criar_usuario(
            empresa_id,
            ativo=False,
        )

        resultado = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].usuario_id,
            usuario_id,
        )

        self.assertFalse(
            resultado[0].ativo
        )

    def test_filtro_somente_usuarios_ativos(self):
        empresa_id = self.criar_empresa()

        ativo = self.criar_usuario(
            empresa_id,
            nome="Maria",
            email="maria@empresa.com",
            ativo=True,
        )

        self.criar_usuario(
            empresa_id,
            nome="João",
            email="joao@empresa.com",
            ativo=False,
        )

        resultado = self.obter_metricas(
            empresa_id,
            somente_ativos=True,
        )

        self.assertEqual(
            len(resultado),
            1,
        )

        self.assertEqual(
            resultado[0].usuario_id,
            ativo,
        )

    def test_ordena_por_quantidade_de_consultas(self):
        empresa_id = self.criar_empresa()

        maria = self.criar_usuario(
            empresa_id,
            nome="Maria",
            email="maria@empresa.com",
        )

        joao = self.criar_usuario(
            empresa_id,
            nome="João",
            email="joao@empresa.com",
        )

        self.registrar_evento(
            empresa_id,
            maria,
            "consulta",
            status_resposta="respondida",
            consultou_ia=True,
        )

        for _ in range(4):
            self.registrar_evento(
                empresa_id,
                joao,
                "consulta",
                status_resposta="respondida",
                consultou_ia=True,
            )

        resultado = self.obter_metricas(
            empresa_id
        )

        self.assertEqual(
            resultado[0].usuario_id,
            joao,
        )

        self.assertEqual(
            resultado[1].usuario_id,
            maria,
        )

    def test_taxas_consolidadas(self):
        usuario = mu.MetricasUsuario(
            usuario_id="usuario-teste",
            empresa_id="empresa-teste",
            nome="Maria",
            email="maria@empresa.com",
            perfil="colaborador",
            ativo=True,
            total_consultas=4,
            consultas_respondidas=2,
            consultas_sem_evidencia=1,
            erros_consulta=1,
            consultas_com_ia=2,
            consultas_sem_ia=1,
            consultas_uso_ia_desconhecido=1,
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

    def test_consulta_sem_status_nao_e_sucesso(self):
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

        usuario = self.obter_metricas(
            empresa_id
        )[0]

        self.assertEqual(
            usuario.total_consultas,
            1,
        )

        self.assertEqual(
            usuario.consultas_respondidas,
            0,
        )

        self.assertEqual(
            usuario.taxa_sucesso,
            0.0,
        )

    def test_converte_metricas_para_dicionario(self):
        usuario = mu.MetricasUsuario(
            usuario_id="usuario-teste",
            empresa_id="empresa-teste",
            nome="Maria",
            email="maria@empresa.com",
            perfil="colaborador",
            ativo=True,
            total_consultas=4,
            consultas_respondidas=3,
            consultas_com_ia=3,
            ultima_atividade=datetime(
                2026,
                11,
                26,
                15,
                0,
                tzinfo=timezone.utc,
            ),
        )

        resultado = (
            mu.metricas_usuario_para_dicionario(
                usuario
            )
        )

        self.assertEqual(
            resultado["nome"],
            "Maria",
        )

        self.assertEqual(
            resultado["total_consultas"],
            4,
        )

        self.assertEqual(
            resultado["taxa_sucesso"],
            75.0,
        )

        self.assertEqual(
            resultado["taxa_utilizacao_ia"],
            75.0,
        )

        self.assertEqual(
            resultado["ultima_atividade"],
            "2026-11-26T15:00:00+00:00",
        )

    def test_converte_metricas_para_tabela(self):
        empresa_id = self.criar_empresa()

        self.criar_usuario(
            empresa_id,
            nome="Maria",
            email="maria@empresa.com",
        )

        self.criar_usuario(
            empresa_id,
            nome="João",
            email="joao@empresa.com",
        )

        metricas = self.obter_metricas(
            empresa_id
        )

        tabela = mu.metricas_usuarios_para_tabela(
            metricas
        )

        self.assertEqual(
            len(tabela),
            2,
        )

        self.assertEqual(
            {
                item["nome"]
                for item in tabela
            },
            {"Maria", "João"},
        )

    def test_tabela_vazia(self):
        resultado = (
            mu.metricas_usuarios_para_tabela(
                ()
            )
        )

        self.assertEqual(
            resultado,
            [],
        )


if __name__ == "__main__":
    unittest.main()