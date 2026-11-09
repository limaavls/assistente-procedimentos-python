import argparse
from pathlib import Path

from sqlalchemy import (
    delete,
    func,
    select,
)

import banco
from modelos import (
    Area,
    Documento,
    Empresa,
    Usuario,
    VersaoDocumento,
    usuario_areas,
)


BASE = Path(__file__).resolve().parent

BANCO_SQLITE_PADRAO = (
    BASE
    / ".dados_corporativos"
    / "assistente.db"
)


class ErroMigracao(ValueError):
    """Erro controlado da migração corporativa."""


TABELAS_ORDEM = (
    Empresa,
    Area,
    Usuario,
    Documento,
    VersaoDocumento,
)


def database_url_sqlite(
    caminho: Path,
) -> str:
    if not isinstance(
        caminho,
        Path,
    ):
        raise ErroMigracao(
            "O caminho do SQLite precisa ser Path."
        )

    if not caminho.is_file():
        raise ErroMigracao(
            "Banco SQLite local não encontrado."
        )

    return (
        "sqlite:///"
        + caminho.resolve().as_posix()
    )


def contar_registros(
    sessao,
) -> dict[str, int]:
    """
    Conta registros relevantes do banco corporativo.
    """
    resultado = {}

    for modelo in TABELAS_ORDEM:
        quantidade = sessao.scalar(
            select(
                func.count()
            )
            .select_from(
                modelo
            )
        )

        resultado[
            modelo.__tablename__
        ] = int(
            quantidade
            or 0
        )

    quantidade_relacoes = sessao.scalar(
        select(
            func.count()
        )
        .select_from(
            usuario_areas
        )
    )

    resultado[
        "usuario_areas"
    ] = int(
        quantidade_relacoes
        or 0
    )

    return resultado


def banco_destino_vazio(
    sessao,
) -> bool:
    contagens = contar_registros(
        sessao
    )

    return all(
        quantidade == 0
        for quantidade
        in contagens.values()
    )


def _copiar_empresas(
    origem,
    destino,
) -> int:
    itens = origem.scalars(
        select(
            Empresa
        )
    ).all()

    for item in itens:
        destino.add(
            Empresa(
                id=item.id,
                nome=item.nome,
                slug=item.slug,
                ativa=item.ativa,
                criado_em_utc=(
                    item.criado_em_utc
                ),
                atualizado_em_utc=(
                    item.atualizado_em_utc
                ),
            )
        )

    destino.flush()

    return len(
        itens
    )


def _copiar_areas(
    origem,
    destino,
) -> int:
    itens = origem.scalars(
        select(
            Area
        )
    ).all()

    for item in itens:
        destino.add(
            Area(
                id=item.id,
                empresa_id=(
                    item.empresa_id
                ),
                nome=item.nome,
                descricao=(
                    item.descricao
                ),
                ativa=item.ativa,
                criado_em_utc=(
                    item.criado_em_utc
                ),
            )
        )

    destino.flush()

    return len(
        itens
    )


def _copiar_usuarios(
    origem,
    destino,
) -> int:
    itens = origem.scalars(
        select(
            Usuario
        )
    ).all()

    for item in itens:
        destino.add(
            Usuario(
                id=item.id,
                empresa_id=(
                    item.empresa_id
                ),
                nome=item.nome,
                email=item.email,
                perfil=item.perfil,
                ativo=item.ativo,
                criado_em_utc=(
                    item.criado_em_utc
                ),
                atualizado_em_utc=(
                    item.atualizado_em_utc
                ),
            )
        )

    destino.flush()

    return len(
        itens
    )


def _copiar_documentos(
    origem,
    destino,
) -> int:
    itens = origem.scalars(
        select(
            Documento
        )
    ).all()

    for item in itens:
        destino.add(
            Documento(
                id=item.id,
                empresa_id=(
                    item.empresa_id
                ),
                area_id=(
                    item.area_id
                ),
                codigo=item.codigo,
                titulo=item.titulo,
                descricao=(
                    item.descricao
                ),
                tipo=item.tipo,
                ativo=item.ativo,
                criado_em_utc=(
                    item.criado_em_utc
                ),
                atualizado_em_utc=(
                    item.atualizado_em_utc
                ),
            )
        )

    destino.flush()

    return len(
        itens
    )


def _copiar_versoes(
    origem,
    destino,
) -> int:
    itens = origem.scalars(
        select(
            VersaoDocumento
        )
    ).all()

    for item in itens:
        destino.add(
            VersaoDocumento(
                id=item.id,
                documento_id=(
                    item.documento_id
                ),
                numero=item.numero,
                status=item.status,
                nome_arquivo=(
                    item.nome_arquivo
                ),
                texto_extraido=(
                    item.texto_extraido
                ),
                data_vigencia=(
                    item.data_vigencia
                ),
                data_revisao_prevista=(
                    item.data_revisao_prevista
                ),
                responsavel=(
                    item.responsavel
                ),
                aprovador=(
                    item.aprovador
                ),
                observacoes=(
                    item.observacoes
                ),
                criado_em_utc=(
                    item.criado_em_utc
                ),
                atualizado_em_utc=(
                    item.atualizado_em_utc
                ),
            )
        )

    destino.flush()

    return len(
        itens
    )


def _copiar_usuario_areas(
    origem,
    destino,
) -> int:
    linhas = origem.execute(
        select(
            usuario_areas.c.usuario_id,
            usuario_areas.c.area_id,
        )
    ).all()

    for linha in linhas:
        destino.execute(
            usuario_areas.insert().values(
                usuario_id=(
                    linha.usuario_id
                ),
                area_id=(
                    linha.area_id
                ),
            )
        )

    destino.flush()

    return len(
        linhas
    )


def migrar_dados(
    fabrica_origem,
    fabrica_destino,
) -> dict[str, int]:
    """
    Copia todos os dados corporativos preservando IDs.

    O banco de destino precisa estar vazio.
    """
    with banco.abrir_sessao(
        fabrica_origem
    ) as origem:
        contagem_origem = (
            contar_registros(
                origem
            )
        )

        with banco.abrir_sessao(
            fabrica_destino
        ) as destino:
            if not banco_destino_vazio(
                destino
            ):
                raise ErroMigracao(
                    "O banco de destino não está vazio. "
                    "A migração foi cancelada."
                )

            copiados = {
                "empresas": (
                    _copiar_empresas(
                        origem,
                        destino,
                    )
                ),
                "areas": (
                    _copiar_areas(
                        origem,
                        destino,
                    )
                ),
                "usuarios": (
                    _copiar_usuarios(
                        origem,
                        destino,
                    )
                ),
                "documentos_corporativos": (
                    _copiar_documentos(
                        origem,
                        destino,
                    )
                ),
                "versoes_documento": (
                    _copiar_versoes(
                        origem,
                        destino,
                    )
                ),
                "usuario_areas": (
                    _copiar_usuario_areas(
                        origem,
                        destino,
                    )
                ),
            }

    if copiados != contagem_origem:
        raise ErroMigracao(
            "A quantidade copiada difere da origem."
        )

    return copiados


def verificar_migracao(
    fabrica_origem,
    fabrica_destino,
) -> tuple[
    dict[str, int],
    dict[str, int],
]:
    with banco.abrir_sessao(
        fabrica_origem
    ) as origem:
        origem_contagens = (
            contar_registros(
                origem
            )
        )

    with banco.abrir_sessao(
        fabrica_destino
    ) as destino:
        destino_contagens = (
            contar_registros(
                destino
            )
        )

    return (
        origem_contagens,
        destino_contagens,
    )


def imprimir_contagens(
    titulo: str,
    contagens: dict[
        str,
        int,
    ],
) -> None:
    print()

    print(
        titulo
    )

    print(
        "-" * 50
    )

    for tabela, quantidade in (
        contagens.items()
    ):
        print(
            f"{tabela:<28} "
            f"{quantidade:>6}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Migra a base corporativa SQLite local "
            "para o DATABASE_URL configurado."
        )
    )

    parser.add_argument(
        "--sqlite",
        type=Path,
        default=(
            BANCO_SQLITE_PADRAO
        ),
        help=(
            "Caminho do banco SQLite de origem."
        ),
    )

    parser.add_argument(
        "--executar",
        action="store_true",
        help=(
            "Executa a migração. "
            "Sem esta opção, faz apenas dry-run."
        ),
    )

    args = parser.parse_args()

    try:
        origem_url = (
            database_url_sqlite(
                args.sqlite
            )
        )

        destino_url = (
            banco.carregar_database_url()
        )

    except (
        ErroMigracao,
        banco.ErroBanco,
    ) as erro:
        print(
            f"Configuração inválida: {erro}"
        )

        return 1

    engine_origem = (
        banco.criar_engine_banco(
            origem_url
        )
    )

    engine_destino = (
        banco.criar_engine_banco(
            destino_url
        )
    )

    try:
        banco.criar_tabelas(
            engine_destino
        )

        fabrica_origem = (
            banco.criar_fabrica_sessoes(
                engine_origem
            )
        )

        fabrica_destino = (
            banco.criar_fabrica_sessoes(
                engine_destino
            )
        )

        with banco.abrir_sessao(
            fabrica_origem
        ) as origem:
            origem_contagens = (
                contar_registros(
                    origem
                )
            )

        with banco.abrir_sessao(
            fabrica_destino
        ) as destino:
            destino_contagens = (
                contar_registros(
                    destino
                )
            )

        imprimir_contagens(
            "ORIGEM SQLITE",
            origem_contagens,
        )

        imprimir_contagens(
            "DESTINO",
            destino_contagens,
        )

        if not args.executar:
            print()

            print(
                "DRY-RUN concluído."
            )

            print(
                "Nenhum dado foi alterado."
            )

            if any(
                destino_contagens.values()
            ):
                print(
                    "ATENÇÃO: o destino já possui dados."
                )

            else:
                print(
                    "Destino vazio e pronto para migração."
                )

            print()

            print(
                "Para executar:"
            )

            print(
                "python migrar_banco_corporativo.py --executar"
            )

            return 0

        copiados = migrar_dados(
            fabrica_origem,
            fabrica_destino,
        )

        imprimir_contagens(
            "REGISTROS COPIADOS",
            copiados,
        )

        origem_final, destino_final = (
            verificar_migracao(
                fabrica_origem,
                fabrica_destino,
            )
        )

        if origem_final != destino_final:
            raise ErroMigracao(
                "A verificação final encontrou diferenças."
            )

        print()

        print(
            "Migração concluída e verificada com sucesso."
        )

        return 0

    except Exception as erro:
        print()

        print(
            "Migração cancelada:"
        )

        print(
            f"{type(erro).__name__}: {erro}"
        )

        return 1

    finally:
        engine_origem.dispose()

        engine_destino.dispose()


if __name__ == "__main__":
    raise SystemExit(
        main()
    )