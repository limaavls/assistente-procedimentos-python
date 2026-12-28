from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modelos import (
    Area,
    Documento,
    Empresa,
    Usuario,
)


PERFIS_VALIDOS = {
    "administrador",
    "gestor",
    "colaborador",
}


class ErroAcesso(ValueError):
    """Erro controlado de usuários e permissões."""


def _texto_obrigatorio(
    valor: str,
    *,
    campo: str,
) -> str:
    if (
        not isinstance(
            valor,
            str,
        )
        or not valor.strip()
    ):
        raise ErroAcesso(
            f"{campo} é obrigatório."
        )

    return valor.strip()


def normalizar_email(
    email: str,
) -> str:
    email = _texto_obrigatorio(
        email,
        campo="E-mail",
    ).casefold()

    if (
        "@" not in email
        or email.startswith("@")
        or email.endswith("@")
    ):
        raise ErroAcesso(
            "E-mail inválido."
        )

    return email


def validar_perfil(
    perfil: str,
) -> str:
    perfil = _texto_obrigatorio(
        perfil,
        campo="Perfil",
    ).casefold()

    if perfil not in PERFIS_VALIDOS:
        raise ErroAcesso(
            "Perfil de usuário inválido."
        )

    return perfil


def obter_empresa(
    sessao: Session,
    empresa_id: str,
) -> Empresa:
    empresa = sessao.get(
        Empresa,
        empresa_id,
    )

    if empresa is None:
        raise ErroAcesso(
            "Empresa não encontrada."
        )

    return empresa


def obter_usuario(
    sessao: Session,
    usuario_id: str,
) -> Usuario:
    usuario = sessao.get(
        Usuario,
        usuario_id,
    )

    if usuario is None:
        raise ErroAcesso(
            "Usuário não encontrado."
        )

    return usuario


def obter_area(
    sessao: Session,
    area_id: str,
) -> Area:
    area = sessao.get(
        Area,
        area_id,
    )

    if area is None:
        raise ErroAcesso(
            "Área não encontrada."
        )

    return area


def criar_usuario(
    sessao: Session,
    *,
    empresa_id: str,
    nome: str,
    email: str,
    perfil: str = "colaborador",
) -> Usuario:
    empresa = obter_empresa(
        sessao,
        empresa_id,
    )

    if not empresa.ativa:
        raise ErroAcesso(
            "Não é possível criar usuário "
            "em empresa inativa."
        )

    nome = _texto_obrigatorio(
        nome,
        campo="Nome",
    )

    email = normalizar_email(
        email
    )

    perfil = validar_perfil(
        perfil
    )

    existente = sessao.scalar(
        select(
            Usuario
        ).where(
            Usuario.empresa_id
            == empresa_id,
            func.lower(
                Usuario.email
            )
            == email,
        )
    )

    if existente is not None:
        raise ErroAcesso(
            "Já existe usuário com esse e-mail "
            "nesta empresa."
        )

    usuario = Usuario(
        empresa_id=empresa_id,
        nome=nome,
        email=email,
        perfil=perfil,
    )

    sessao.add(
        usuario
    )

    sessao.flush()

    return usuario


def vincular_usuario_area(
    sessao: Session,
    *,
    usuario_id: str,
    area_id: str,
) -> Usuario:
    usuario = obter_usuario(
        sessao,
        usuario_id,
    )

    area = obter_area(
        sessao,
        area_id,
    )

    if (
        usuario.empresa_id
        != area.empresa_id
    ):
        raise ErroAcesso(
            "Usuário e área pertencem "
            "a empresas diferentes."
        )

    if not area.ativa:
        raise ErroAcesso(
            "A área está inativa."
        )

    if area not in usuario.areas:
        usuario.areas.append(
            area
        )

    sessao.flush()

    return usuario


def desvincular_usuario_area(
    sessao: Session,
    *,
    usuario_id: str,
    area_id: str,
) -> Usuario:
    usuario = obter_usuario(
        sessao,
        usuario_id,
    )

    area = obter_area(
        sessao,
        area_id,
    )

    if area in usuario.areas:
        usuario.areas.remove(
            area
        )

    sessao.flush()

    return usuario


def usuario_pode_acessar_documento(
    usuario: Usuario,
    documento: Documento,
) -> bool:
    """
    Regras atuais:

    - usuário precisa estar ativo;
    - empresa do usuário precisa estar ativa;
    - documento precisa estar ativo;
    - ambos precisam pertencer à mesma empresa;
    - administrador acessa tudo da própria empresa;
    - documento sem área é geral;
    - demais perfis precisam pertencer à área.
    """
    if not usuario.ativo:
        return False

    if not usuario.empresa.ativa:
        return False

    if not documento.ativo:
        return False

    if (
        usuario.empresa_id
        != documento.empresa_id
    ):
        return False

    if (
        usuario.perfil
        == "administrador"
    ):
        return True

    if documento.area_id is None:
        return True

    return any(
        area.id
        == documento.area_id
        and area.ativa
        for area in usuario.areas
    )


def listar_documentos_permitidos(
    sessao: Session,
    *,
    usuario_id: str,
) -> tuple[
    Documento,
    ...
]:
    usuario = obter_usuario(
        sessao,
        usuario_id,
    )

    if not usuario.ativo:
        return ()

    consulta = (
        select(
            Documento
        )
        .where(
            Documento.empresa_id
            == usuario.empresa_id,
            Documento.ativo.is_(
                True
            ),
        )
        .order_by(
            Documento.codigo
        )
    )

    candidatos = (
        sessao.scalars(
            consulta
        )
        .all()
    )

    permitidos = [
        documento
        for documento in candidatos
        if usuario_pode_acessar_documento(
            usuario,
            documento,
        )
    ]

    return tuple(
        permitidos
    )


def alterar_perfil(
    sessao: Session,
    *,
    usuario_id: str,
    perfil: str,
) -> Usuario:
    usuario = obter_usuario(
        sessao,
        usuario_id,
    )

    usuario.perfil = (
        validar_perfil(
            perfil
        )
    )

    sessao.flush()

    return usuario


def desativar_usuario(
    sessao: Session,
    *,
    usuario_id: str,
) -> Usuario:
    usuario = obter_usuario(
        sessao,
        usuario_id,
    )

    usuario.ativo = False

    sessao.flush()

    return usuario