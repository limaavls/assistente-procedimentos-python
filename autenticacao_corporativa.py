from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import (
    Session,
    selectinload,
)

from modelos import (
    Empresa,
    Usuario,
)


class ErroAutenticacaoCorporativa(
    ValueError
):
    """Erro controlado de autenticação corporativa."""


@dataclass(frozen=True)
class IdentidadeOIDC:
    """
    Identidade devolvida pelo provedor OIDC.

    O provedor confirma quem é a pessoa.
    Nosso banco decide quais permissões ela possui.
    """

    email: str
    nome: str | None
    subject: str | None


@dataclass(frozen=True)
class VinculoCorporativo:
    """
    Representação imutável do vínculo entre
    uma identidade autenticada e uma empresa.
    """

    usuario_id: str

    empresa_id: str
    empresa_nome: str
    empresa_slug: str

    nome: str
    email: str
    perfil: str

    areas: tuple[str, ...]


def normalizar_email(
    valor: str,
) -> str:
    if (
        not isinstance(
            valor,
            str,
        )
        or not valor.strip()
    ):
        raise ErroAutenticacaoCorporativa(
            "A identidade autenticada não possui e-mail."
        )

    email = (
        valor.strip()
        .casefold()
    )

    if (
        "@" not in email
        or email.startswith(
            "@"
        )
        or email.endswith(
            "@"
        )
    ):
        raise ErroAutenticacaoCorporativa(
            "O provedor retornou um e-mail inválido."
        )

    return email


def identidade_de_claims(
    claims: Mapping,
) -> IdentidadeOIDC:
    """
    Converte claims OIDC em uma identidade interna.

    Google normalmente fornece `email`.
    Microsoft pode fornecer `email` ou
    `preferred_username`.

    Nenhum token é persistido no banco.
    """
    if not isinstance(
        claims,
        Mapping,
    ):
        raise ErroAutenticacaoCorporativa(
            "Dados de autenticação inválidos."
        )

    email_bruto = claims.get(
        "email"
    )

    if not email_bruto:
        candidato = claims.get(
            "preferred_username"
        )

        if (
            isinstance(
                candidato,
                str,
            )
            and "@"
            in candidato
        ):
            email_bruto = candidato

    email = normalizar_email(
        email_bruto
    )

    nome_bruto = claims.get(
        "name"
    )

    nome = (
        nome_bruto.strip()
        if (
            isinstance(
                nome_bruto,
                str,
            )
            and nome_bruto.strip()
        )
        else None
    )

    subject_bruto = claims.get(
        "sub"
    )

    subject = (
        subject_bruto.strip()
        if (
            isinstance(
                subject_bruto,
                str,
            )
            and subject_bruto.strip()
        )
        else None
    )

    return IdentidadeOIDC(
        email=email,
        nome=nome,
        subject=subject,
    )


def listar_vinculos_por_email(
    sessao: Session,
    *,
    email: str,
) -> tuple[
    VinculoCorporativo,
    ...
]:
    """
    Localiza todos os vínculos ativos desse e-mail.

    Um mesmo e-mail pode, legitimamente,
    participar de mais de uma empresa.
    """
    email = normalizar_email(
        email
    )

    consulta = (
        select(
            Usuario
        )
        .join(
            Usuario.empresa
        )
        .options(
            selectinload(
                Usuario.empresa
            ),
            selectinload(
                Usuario.areas
            ),
        )
        .where(
            func.lower(
                Usuario.email
            )
            == email,
            Usuario.ativo.is_(
                True
            ),
            Empresa.ativa.is_(
                True
            ),
        )
        .order_by(
            Empresa.nome,
            Usuario.nome,
        )
    )

    usuarios = (
        sessao.scalars(
            consulta
        )
        .all()
    )

    return tuple(
        VinculoCorporativo(
            usuario_id=usuario.id,
            empresa_id=(
                usuario.empresa_id
            ),
            empresa_nome=(
                usuario.empresa.nome
            ),
            empresa_slug=(
                usuario.empresa.slug
            ),
            nome=usuario.nome,
            email=usuario.email,
            perfil=usuario.perfil,
            areas=tuple(
                sorted(
                    area.nome
                    for area
                    in usuario.areas
                    if area.ativa
                )
            ),
        )
        for usuario
        in usuarios
    )


def resolver_vinculo_unico(
    sessao: Session,
    *,
    email: str,
) -> VinculoCorporativo:
    """
    Resolve automaticamente quando o e-mail
    pertence a uma única empresa.

    Se houver mais de uma, a interface deve pedir
    ao usuário qual organização deseja acessar.
    """
    vinculos = (
        listar_vinculos_por_email(
            sessao,
            email=email,
        )
    )

    if not vinculos:
        raise ErroAutenticacaoCorporativa(
            "Seu e-mail não possui acesso ativo "
            "a nenhuma empresa cadastrada."
        )

    if len(
        vinculos
    ) > 1:
        raise ErroAutenticacaoCorporativa(
            "Seu e-mail possui acesso a mais de uma empresa."
        )

    return vinculos[
        0
    ]


def localizar_vinculo(
    vinculos,
    *,
    empresa_id: str,
) -> VinculoCorporativo:
    """
    Seleciona um vínculo entre os previamente
    autorizados para aquela identidade.

    Não faz nova consulta nem aceita IDs arbitrários.
    """
    for vinculo in vinculos:
        if (
            vinculo.empresa_id
            == empresa_id
        ):
            return vinculo

    raise ErroAutenticacaoCorporativa(
        "A identidade autenticada não possui "
        "acesso a essa empresa."
    )