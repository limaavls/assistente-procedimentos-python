import json

from datetime import date
from decimal import Decimal

from sqlalchemy import select

import banco

import metricas_utilizacao_ia as mu
import metricas_modelos_ia as mm
import cobertura_tokens_ia as ct
import metricas_custos_ia as mc
import conversao_monetaria_ia as cm

from modelos import Empresa


DATA_REFERENCIA_TARIFAS = date(
    2026, 11, 27
)

COTACAO_TESTE = Decimal("5.50")


def exibir_dados(titulo, dados):

    print("\n" + "=" * 70)

    print(titulo)

    print("=" * 70)

    print(
        json.dumps(
            dados,
            ensure_ascii=False,
            indent=4,
        )
    )


def validar_empresa(
    sessao,
    empresa,
    cotacao,
):

    print("\n" + "#" * 70)

    print(
        f"EMPRESA: {empresa.nome}"
    )

    print("#" * 70)

    utilizacao = (
        mu.gerar_metricas_utilizacao_ia(
            sessao,
            empresa_id=empresa.id,
        )
    )

    exibir_dados(

        "1. METRICAS DE UTILIZACAO",

        mu.metricas_utilizacao_para_dicionario(
            utilizacao
        ),
    )

    modelos = mm.gerar_metricas_modelos_ia(
        sessao,
        empresa_id=empresa.id,
    )

    exibir_dados(

        "2. CONSUMO POR MODELO",

        mm.metricas_modelos_para_tabela(
            modelos
        ),
    )

    cobertura = ct.gerar_cobertura_tokens_ia(
        sessao,
        empresa_id=empresa.id,
    )

    exibir_dados(

        "3. COBERTURA DOS METADADOS",

        ct.cobertura_tokens_para_dicionario(
            cobertura
        ),
    )

    custos_historicos = (
        mc.gerar_metricas_custos_ia(
            sessao,
            empresa_id=empresa.id,
        )
    )

    exibir_dados(

        "4. ESTIMATIVA FINANCEIRA HISTORICA",

        mc.metricas_custos_para_dicionario(
            custos_historicos
        ),
    )

    custos_simulados = (
        mc.gerar_metricas_custos_ia(
            sessao,
            empresa_id=empresa.id,
            data_referencia_tarifas=(
                DATA_REFERENCIA_TARIFAS
            ),
        )
    )

    exibir_dados(

        "5. SIMULACAO COM TARIFA DE REFERENCIA",

        mc.metricas_custos_para_dicionario(
            custos_simulados
        ),
    )

    custos_reais = cm.converter_metricas_custos(

        metricas=custos_simulados,

        cotacao=cotacao,
    )

    exibir_dados(

        "6. CONVERSAO ESTIMADA PARA BRL",

        cm.metricas_convertidas_para_dicionario(
            custos_reais
        ),
    )

    total_modelos = sum(

        item.total_chamadas

        for item in modelos
    )

    total_tokens_modelos = sum(

        item.tokens_total

        for item in modelos
    )

    verificacoes = {

        "chamadas_modelos_consistentes": (
            total_modelos
            == utilizacao.total_chamadas
        ),

        "tokens_modelos_consistentes": (
            total_tokens_modelos
            == utilizacao.tokens_total
        ),

        "cobertura_consistente": (
            cobertura.total_chamadas
            == utilizacao.total_chamadas
        ),

        "custos_historicos_consistentes": (
            custos_historicos.total_chamadas
            == utilizacao.total_chamadas
        ),

        "custos_simulados_consistentes": (
            custos_simulados.total_chamadas
            == utilizacao.total_chamadas
        ),

        "classificacao_financeira_consistente": (

            custos_simulados.chamadas_custo_determinado

            + custos_simulados.chamadas_custo_indeterminado

            == utilizacao.total_chamadas
        ),
    }

    for categoria in ct.CATEGORIAS_TOKENS:

        verificacoes[
            f"{categoria}_consistente"
        ] = (

            cobertura
            .obter_categoria(categoria)
            .tokens_conhecidos

            == getattr(
                utilizacao,
                categoria,
            )
        )

    exibir_dados(

        "7. VERIFICACOES DE CONSISTENCIA",

        verificacoes,
    )

    if not all(
        verificacoes.values()
    ):

        raise RuntimeError(
            "Foram encontradas divergencias "
            "nos indicadores consolidados."
        )

    print(
        "\nCONSISTENCIA DA EMPRESA: OK"
    )

    return utilizacao.total_chamadas


def main():

    print(
        "\nVALIDACAO FINANCEIRA DA IA"
    )

    print(
        "Modo: somente leitura"
    )

    print(
        "Nenhuma chamada a Gemini sera realizada."
    )

    print(
        "A cotacao utilizada e ficticia."
    )

    cotacao = cm.CotacaoCambial(

        valor=COTACAO_TESTE,

        data_referencia=(
            DATA_REFERENCIA_TARIFAS
        ),

        fonte="Cotacao hipotetica de validacao",
    )

    database_url = banco.carregar_database_url()

    engine = banco.criar_engine_banco(
        database_url
    )

    try:

        if engine.dialect.name != "postgresql":

            raise RuntimeError(
                "Esta validacao exige uma "
                "conexao PostgreSQL."
            )

        fabrica = banco.criar_fabrica_sessoes(
            engine
        )

        total_empresas = 0

        total_chamadas = 0

        with fabrica() as sessao:

            from sqlalchemy import text

            sessao.execute(
                text(
                    "SET TRANSACTION ISOLATION LEVEL "
                    "REPEATABLE READ, READ ONLY"
                )
            )

            empresas = sessao.scalars(

                select(Empresa)

                .order_by(Empresa.nome.asc())

            ).all()

            for empresa in empresas:

                quantidade = validar_empresa(

                    sessao,

                    empresa,

                    cotacao,
                )

                total_empresas += 1

                total_chamadas += quantidade

            sessao.rollback()

        print("\n" + "=" * 70)

        print("RESULTADO FINAL")

        print("=" * 70)

        print(
            f"Empresas verificadas: {total_empresas}"
        )

        print(
            f"Chamadas analisadas: {total_chamadas}"
        )

        if total_chamadas == 0:

            print(
                "ATENCAO: Nenhum registro real encontrado. "
                "A validacao financeira ainda esta incompleta."
            )

            return

        print(
            "VERIFICACOES DE CONSISTENCIA: OK"
        )

        print(
            "Nenhum registro foi alterado."
        )

        print(
            "Nenhum credito da Gemini foi consumido."
        )

    finally:

        engine.dispose()


if __name__ == "__main__":
    main()