"""
Quem pode abrir o painel administrativo.

O painel é o console do operador da plataforma: lista todas as empresas,
cria empresas e mostra a auditoria de todas. Por isso o acesso não vem do
cadastro de usuários de uma empresa, e sim de uma lista explícita de
e-mails em OPERADORES_PLATAFORMA (.env ou ambiente), separados por vírgula
ou ponto e vírgula. Sem a lista, ninguém entra (fail closed).
"""

import os
import re
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values

import autenticacao_corporativa as auth

VARIAVEL_OPERADORES = "OPERADORES_PLATAFORMA"


class ErroAcessoPainel(PermissionError):
    """Acesso ao painel administrativo negado."""


def interpretar_operadores(valor: str | None) -> frozenset[str]:
    if not valor:
        return frozenset()
    emails = set()
    for item in re.split(r"[,;]", valor):
        if item.strip():
            try:
                emails.add(auth.normalizar_email(item))
            except auth.ErroAutenticacaoCorporativa:
                continue  # entrada malformada é ignorada, nunca vira curinga
    return frozenset(emails)


def carregar_operadores(pasta_base: Path) -> frozenset[str]:
    valor = os.getenv(VARIAVEL_OPERADORES)
    if valor is None:
        valor = dotenv_values(pasta_base / ".env").get(VARIAVEL_OPERADORES)
    return interpretar_operadores(valor)


def autorizar_operador(claims: Mapping, operadores: frozenset[str]) -> auth.IdentidadeOIDC:
    """Devolve a identidade se ela for um operador com e-mail verificado."""
    if not operadores:
        raise ErroAcessoPainel(
            "Painel administrativo sem operadores configurados "
            f"({VARIAVEL_OPERADORES})."
        )
    try:
        identidade = auth.identidade_de_claims(claims)
    except auth.ErroAutenticacaoCorporativa:
        raise ErroAcessoPainel("Acesso não autorizado.") from None
    # Sem a confirmação do provedor, o e-mail não prova a identidade.
    if claims.get("email_verified") is not True or identidade.email not in operadores:
        raise ErroAcessoPainel("Acesso não autorizado.")
    return identidade
