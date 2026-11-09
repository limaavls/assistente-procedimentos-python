import os
from contextlib import contextmanager
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Session,
    sessionmaker,
)


BASE = Path(__file__).resolve().parent


class ErroBanco(ValueError):
    """Erro controlado da camada de persistência."""


class BaseModelo(DeclarativeBase):
    """Base declarativa dos modelos do sistema."""


def normalizar_database_url(
    valor: str,
) -> str:
    """
    Normaliza e valida a URL do banco.

    Produção:
        postgresql+psycopg://...

    Também aceita:
        postgresql://...

    Testes:
        sqlite://...
    """
    if not isinstance(
        valor,
        str,
    ):
        raise ErroBanco(
            "DATABASE_URL precisa ser texto."
        )

    valor = valor.strip()

    if not valor:
        raise ErroBanco(
            "DATABASE_URL está vazia."
        )

    if valor.startswith(
        "postgresql://"
    ):
        return valor.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )

    if valor.startswith(
        "postgresql+psycopg://"
    ):
        return valor

    if valor.startswith(
        "sqlite://"
    ):
        return valor

    raise ErroBanco(
        "DATABASE_URL precisa usar PostgreSQL "
        "ou SQLite para testes."
    )


def carregar_database_url(
    *,
    base: Path = BASE,
    obrigatoria: bool = True,
) -> str | None:
    """
    Carrega DATABASE_URL.

    A variável de ambiente tem prioridade
    sobre o arquivo .env.
    """
    config = dotenv_values(
        base
        / ".env"
    )

    valor = (
        os.getenv(
            "DATABASE_URL"
        )
        or config.get(
            "DATABASE_URL"
        )
        or ""
    ).strip()

    if not valor:
        if obrigatoria:
            raise ErroBanco(
                "DATABASE_URL não foi configurada."
            )

        return None

    return normalizar_database_url(
        valor
    )


def criar_engine_banco(
    database_url: str,
    *,
    echo: bool = False,
) -> Engine:
    """
    Cria a engine SQLAlchemy.

    Nenhuma conexão é aberta até que seja necessária.
    """
    url = normalizar_database_url(
        database_url
    )

    argumentos = {
        "echo": echo,
        "pool_pre_ping": True,
    }

    if url.startswith(
        "sqlite://"
    ):
        argumentos[
            "connect_args"
        ] = {
            "check_same_thread": False
        }

    return create_engine(
        url,
        **argumentos,
    )


def criar_fabrica_sessoes(
    engine: Engine,
):
    """
    Cria fábrica de sessões isolada da engine global.
    """
    if not isinstance(
        engine,
        Engine,
    ):
        raise ErroBanco(
            "Engine inválida."
        )

    return sessionmaker(
        bind=engine,
        class_=Session,
        expire_on_commit=False,
    )


def criar_tabelas(
    engine: Engine,
) -> None:
    """
    Cria as tabelas registradas nos modelos.

    Esta função será útil inicialmente em testes
    e desenvolvimento.

    Migrações versionadas serão adicionadas
    posteriormente.
    """
    if not isinstance(
        engine,
        Engine,
    ):
        raise ErroBanco(
            "Engine inválida."
        )

    # Import tardio para registrar os modelos
    # sem criar dependência circular.
    import modelos  # noqa: F401

    BaseModelo.metadata.create_all(
        engine
    )


@contextmanager
def abrir_sessao(
    fabrica,
):
    """
    Context manager de transação.

    Sucesso:
        commit

    Erro:
        rollback

    Sempre:
        close
    """
    sessao = fabrica()

    try:
        yield sessao

        sessao.commit()

    except Exception:
        sessao.rollback()

        raise

    finally:
        sessao.close()