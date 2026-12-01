"""
Leitura e gravação da configuração corporativa (subetapa 8.2).

A empresa é sempre derivada do usuário autenticado, nunca de um
empresa_id recebido da interface.
"""

from dataclasses import fields

from sqlalchemy.orm import Session

import auditoria
from configuracoes_corporativas import ConfiguracaoCorporativa
from controle_acesso import ErroAcesso
from modelos import ConfiguracaoEmpresa, Usuario

_CAMPOS = tuple(
    campo.name for campo in fields(ConfiguracaoCorporativa) if campo.name != "empresa_id"
)


def _usuario_autorizado(sessao: Session, usuario_id: str) -> Usuario:
    usuario = sessao.get(Usuario, usuario_id) if isinstance(usuario_id, str) else None
    # Mesma mensagem para todos os casos: não revela se o usuário existe.
    if usuario is None or not usuario.ativo or not usuario.empresa.ativa:
        raise ErroAcesso("Acesso não autorizado.")
    return usuario


def obter_configuracao(sessao: Session, *, usuario_id: str) -> ConfiguracaoCorporativa:
    """Configuração da empresa do usuário; sem registro, devolve o padrão."""
    usuario = _usuario_autorizado(sessao, usuario_id)
    registro = sessao.get(ConfiguracaoEmpresa, usuario.empresa_id)
    if registro is None:
        return ConfiguracaoCorporativa(
            empresa_id=usuario.empresa_id,
            nome_comercial=usuario.empresa.nome,
        )
    return ConfiguracaoCorporativa(
        empresa_id=registro.empresa_id,
        **{campo: getattr(registro, campo) for campo in _CAMPOS},
    )


def salvar_configuracao(
    sessao: Session,
    *,
    usuario_id: str,
    configuracao: ConfiguracaoCorporativa,
) -> ConfiguracaoCorporativa:
    """Grava a configuração. Exige administrador ativo da própria empresa."""
    if not isinstance(configuracao, ConfiguracaoCorporativa):
        raise TypeError("configuracao deve ser ConfiguracaoCorporativa.")

    usuario = _usuario_autorizado(sessao, usuario_id)
    if usuario.perfil != "administrador" or configuracao.empresa_id != usuario.empresa_id:
        raise ErroAcesso("Acesso não autorizado.")

    registro = sessao.get(ConfiguracaoEmpresa, usuario.empresa_id)
    if registro is None:
        registro = ConfiguracaoEmpresa(empresa_id=usuario.empresa_id)
        sessao.add(registro)

    alterados = [
        campo
        for campo in _CAMPOS
        if getattr(registro, campo) != getattr(configuracao, campo)
    ]
    for campo in alterados:
        setattr(registro, campo, getattr(configuracao, campo))
    sessao.flush()

    if alterados:
        # Só os nomes dos campos: os valores podem conter dados da empresa.
        auditoria.registrar_evento(
            sessao,
            empresa_id=usuario.empresa_id,
            usuario_id=usuario.id,
            evento="configuracao_alterada",
            detalhes="Campos alterados: " + ", ".join(alterados),
        )

    return configuracao
