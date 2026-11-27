import json

from sqlalchemy import select, text

import banco
import metricas_desempenho_ia as md
import metricas_utilizacao_ia as mu
import metricas_modelos_ia as mm
import periodos_metricas as pm

from modelos import Empresa


META_DESEMPENHO_MS = 5000.0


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


def validar_indicadores(
    desempenho,
    utilizacao,
):

    verificacoes = {

        "total_chamadas_consistente": (
            desempenho.total_chamadas
            == utilizacao.total_chamadas
        ),

        "chamadas_sucesso_consistentes": (
            desempenho.chamadas_sucesso
            == utilizacao.chamadas_sucesso
        ),

        "chamadas_erro_consistentes": (
            desempenho.chamadas_erro
            == utilizacao.chamadas_erro
        ),

        "classificacao_duracoes_consistente": (
            desempenho.chamadas_duracao_valida
            + desempenho.chamadas_duracao_invalida
            == desempenho.total_chamadas
        ),

        "classificacao_meta_consistente": (
            desempenho.chamadas_dentro_meta
            + desempenho.chamadas_acima_meta
            == desempenho.chamadas_duracao_valida
        ),
    }

    if desempenho.chamadas_duracao_valida > 0:

        verificacoes["ordem_percentis_correta"] = (

            desempenho.duracao_minima_ms

            <= desempenho.p50_ms

            <= desempenho.p90_ms

            <= desempenho.p95_ms

            <= desempenho.p99_ms

            <= desempenho.duracao_maxima_ms
        )

        verificacoes["media_dentro_dos_limites"] = (

            desempenho.duracao_minima_ms

            <= desempenho.duracao_media_ms

            <= desempenho.duracao_maxima_ms
        )

        verificacoes["percentuais_meta_consistentes"] = (

            abs(
                desempenho.percentual_dentro_meta
                + desempenho.percentual_acima_meta
                - 100.0
            ) <= 0.02
        )

    else:

        verificacoes["ausencia_duracoes_preservada"] = (

            desempenho.duracao_media_ms is None

            and desempenho.duracao_minima_ms is None

            and desempenho.duracao_maxima_ms is None

            and desempenho.p50_ms is None

            and desempenho.p90_ms is None

            and desempenho.p95_ms is None

            and desempenho.p99_ms is None
        )

    exibir_dados(
        "VERIFICACOES DE CONSISTENCIA",
        verificacoes,
    )

    if not all(verificacoes.values()):

        raise RuntimeError(
            "Foram encontradas divergencias "
            "nas metricas de desempenho."
        )


def validar_empresa(
    sessao,
    empresa,
    periodo,
):

    print("\n" + "#" * 70)
    print(f"EMPRESA: {empresa.nome}")
    print(f"PERIODO: {periodo.identificador}")
    print("#" * 70)

    desempenho = (
        md.gerar_metricas_desempenho_ia(
            sessao,
            empresa_id=empresa.id,
            periodo=periodo,
            meta_ms=META_DESEMPENHO_MS,
        )
    )

    utilizacao = (
        mu.gerar_metricas_utilizacao_ia(
            sessao,
            empresa_id=empresa.id,
            periodo=periodo,
        )
    )

    exibir_dados(

        "1. METRICAS GERAIS DE DESEMPENHO",

        md.metricas_desempenho_para_dicionario(
            desempenho
        ),
    )

    modelos = mm.gerar_metricas_modelos_ia(
        sessao,
        empresa_id=empresa.id,
        periodo=periodo,
    )

    desempenho_modelos = []

    for modelo in modelos:

        metricas = (
            md.gerar_metricas_desempenho_ia(
                sessao,
                empresa_id=empresa.id,
                provedor=modelo.provedor,
                modelo=modelo.modelo,
                periodo=periodo,
                meta_ms=META_DESEMPENHO_MS,
            )
        )

        if (
            metricas.total_chamadas
            != modelo.total_chamadas
        ):

            raise RuntimeError(
                "Divergencia encontrada nas "
                "metricas por modelo."
            )

        desempenho_modelos.append(
            md.metricas_desempenho_para_dicionario(
                metricas
            )
        )

    exibir_dados(

        "2. DESEMPENHO POR PROVEDOR E MODELO",

        desempenho_modelos,
    )

    total_chamadas_modelos = sum(

        item["total_chamadas"]

        for item in desempenho_modelos
    )

    if (
        total_chamadas_modelos
        != desempenho.total_chamadas
    ):

        raise RuntimeError(
            "O total de chamadas por modelo "
            "nao corresponde ao total da empresa."
        )

    validar_indicadores(
        desempenho,
        utilizacao,
    )

    print(
        "\nCONSISTENCIA DA EMPRESA: OK"
    )

    return desempenho.total_chamadas


def main():

    print("\nVALIDACAO DE DESEMPENHO DA IA")
    print("Modo: somente leitura")
    print("Nenhuma chamada a Gemini sera realizada.")
    print(
        f"Meta de desempenho: "
        f"{META_DESEMPENHO_MS / 1000} segundos"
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

        total_validacoes = 0

        periodos = (

            pm.resolver_periodo(
                "todo_historico"
            ),

            pm.resolver_periodo(
                "ultimos_7_dias"
            ),

            pm.resolver_periodo(
                "ultimos_30_dias"
            ),
        )

        with fabrica() as sessao:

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

                total_empresas += 1

                for periodo in periodos:

                    quantidade = validar_empresa(
                        sessao,
                        empresa,
                        periodo,
                    )

                    total_validacoes += 1

                    if (
                        periodo.identificador
                        == "todo_historico"
                    ):

                        total_chamadas += quantidade

            sessao.rollback()

        print("\n" + "=" * 70)
        print("RESULTADO FINAL")
        print("=" * 70)

        print(
            f"Empresas verificadas: "
            f"{total_empresas}"
        )

        print(
            f"Chamadas reais analisadas: "
            f"{total_chamadas}"
        )

        print(
            f"Validacoes por empresa e periodo: "
            f"{total_validacoes}"
        )

        if total_chamadas == 0:

            print(
                "ATENCAO: Nenhuma chamada real encontrada. "
                "A validacao de desempenho permanece incompleta."
            )

            return

        print(
            "VERIFICACOES DE DESEMPENHO: OK"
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