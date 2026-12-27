"""
Cria a empresa de demonstração Panda Solutions (etapa 9).

Uso:
    python semear_demonstracao.py --admin-email voce@gmail.com
    python semear_demonstracao.py --admin-email voce@gmail.com --logo logo.png
    python semear_demonstracao.py --admin-email voce@gmail.com --banco URL --executar

Sem --banco, grava num SQLite próprio da demonstração
(.dados_corporativos/demonstracao.db). Qualquer outro banco exige --executar;
sem ele, apenas lista o que seria criado. Rodar de novo não duplica nada.

Todo o conteúdo é fictício. Os usuários extras usam o domínio reservado
.invalid e não conseguem fazer login: servem para demonstrar perfis e áreas.
"""

import argparse
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import select

import banco
import controle_acesso as ca
import governanca_documental as gd
from configuracoes_corporativas import ConfiguracaoCorporativa
from modelos import Empresa
from persistencia_configuracoes_corporativas import salvar_configuracao, salvar_logotipo

BASE = Path(__file__).resolve().parent
PASTA_POPS = BASE / "demonstracao" / "pops"
BANCO_DEMONSTRACAO = BASE / ".dados_corporativos" / "demonstracao.db"

SLUG = "panda-solutions-demo"
NOME_EMPRESA = "Panda Solutions"
AREAS = ("Almoxarifado", "Recursos Humanos", "Financeiro")


@dataclass(frozen=True)
class DocumentoDemo:
    codigo: str
    titulo: str
    area: str | None  # None = documento geral, visível a todos
    arquivo: str


DOCUMENTOS = (
    DocumentoDemo("POP-ALM-001", "Recebimento de materiais", "Almoxarifado",
                  "POP-ALM-001_recebimento_de_materiais.txt"),
    DocumentoDemo("POP-RH-002", "Solicitação de férias", "Recursos Humanos",
                  "POP-RH-002_solicitacao_de_ferias.txt"),
    DocumentoDemo("POP-TI-003", "Abertura de chamado de suporte técnico", None,
                  "POP-TI-003_abertura_de_chamado.txt"),
    DocumentoDemo("POP-FIN-004", "Reembolso de despesas de viagem", "Financeiro",
                  "POP-FIN-004_reembolso_de_despesas.txt"),
)

# (nome, e-mail, perfil, áreas)
USUARIOS_FICTICIOS = (
    ("Gabriel Gestor", "gestor@panda-demo.invalid", "gestor", ("Recursos Humanos", "Financeiro")),
    ("Carla Colaboradora", "colaboradora@panda-demo.invalid", "colaborador", ("Almoxarifado",)),
)

CONFIGURACAO = dict(
    nome_comercial=NOME_EMPRESA,
    nome_assistente="Assistente de Procedimentos",
    cor_primaria="#FEE914",
    cor_secundaria="#09080F",
    cor_destaque="#01DFFD",
    mensagem_boas_vindas="Olá! Pergunte sobre os procedimentos da Panda Solutions.",
    descricao="Ambiente de demonstração com procedimentos fictícios.",
)


def semear(sessao, *, admin_email: str, logo: bytes | None = None) -> list[str]:
    """Cria o que falta e devolve um relatório. Idempotente."""
    relatorio = []
    empresa = sessao.scalar(select(Empresa).where(Empresa.slug == SLUG))
    if empresa is None:
        empresa = Empresa(nome=NOME_EMPRESA, slug=SLUG)
        sessao.add(empresa)
        sessao.flush()
        relatorio.append(f"empresa criada: {NOME_EMPRESA}")
    else:
        relatorio.append(f"empresa já existia: {NOME_EMPRESA}")

    areas = {area.nome: area for area in empresa.areas}
    for nome in AREAS:
        if nome not in areas:
            areas[nome] = gd.criar_area(sessao, empresa_id=empresa.id, nome=nome)
            relatorio.append(f"área criada: {nome}")

    usuarios = {usuario.email: usuario for usuario in empresa.usuarios}
    admin_email = ca.normalizar_email(admin_email)
    pessoas = (("Administrador da demonstração", admin_email, "administrador", ()),) + USUARIOS_FICTICIOS
    for nome, email, perfil, nomes_areas in pessoas:
        if email not in usuarios:
            usuarios[email] = ca.criar_usuario(
                sessao, empresa_id=empresa.id, nome=nome, email=email, perfil=perfil
            )
            for nome_area in nomes_areas:
                ca.vincular_usuario_area(
                    sessao, usuario_id=usuarios[email].id, area_id=areas[nome_area].id
                )
            relatorio.append(f"usuário criado: {email} ({perfil})")
    admin = usuarios[admin_email]
    if admin.perfil != "administrador" or not admin.ativo:
        raise ValueError(f"{admin_email} já existe na demonstração sem ser administrador ativo.")

    documentos = {documento.codigo: documento for documento in empresa.documentos}
    for item in DOCUMENTOS:
        if item.codigo in documentos:
            continue
        documento = gd.criar_documento(
            sessao,
            empresa_id=empresa.id,
            codigo=item.codigo,
            titulo=item.titulo,
            area_id=areas[item.area].id if item.area else None,
            tipo="POP",
        )
        versao = gd.criar_nova_versao(
            sessao,
            documento_id=documento.id,
            nome_arquivo=item.arquivo,
            texto_extraido=(PASTA_POPS / item.arquivo).read_text(encoding="utf-8"),
            responsavel="Equipe de demonstração",
        )
        gd.publicar_versao(sessao, versao_id=versao.id, data_vigencia=date(2026, 12, 1))
        relatorio.append(f"documento publicado: {item.codigo}")

    salvar_configuracao(
        sessao,
        usuario_id=admin.id,
        configuracao=ConfiguracaoCorporativa(empresa_id=empresa.id, **CONFIGURACAO),
    )
    if logo is not None:
        salvar_logotipo(sessao, usuario_id=admin.id, dados=logo)
        relatorio.append("logotipo aplicado")
    relatorio.append("identidade visual aplicada")
    return relatorio


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--admin-email", required=True,
                        help="E-mail Google que vai entrar como administrador da demonstração.")
    parser.add_argument("--logo", type=Path, help="PNG, JPEG ou WebP do logotipo (opcional).")
    parser.add_argument("--banco", help="URL do banco. Padrão: SQLite próprio da demonstração.")
    parser.add_argument("--executar", action="store_true",
                        help="Necessário para gravar em um banco diferente do padrão.")
    args = parser.parse_args(argumentos)

    if args.banco is None:
        BANCO_DEMONSTRACAO.parent.mkdir(parents=True, exist_ok=True)
        url = "sqlite:///" + BANCO_DEMONSTRACAO.as_posix()
    else:
        url = banco.normalizar_database_url(args.banco)
        if not args.executar:
            print("Simulação: nada foi gravado. Use --executar para gravar neste banco.")
            print(f"Seriam criados: empresa {NOME_EMPRESA}, {len(AREAS)} áreas, "
                  f"{1 + len(USUARIOS_FICTICIOS)} usuários e {len(DOCUMENTOS)} documentos.")
            return 0

    logo = args.logo.read_bytes() if args.logo else None
    engine = banco.criar_engine_banco(url)
    try:
        banco.criar_tabelas(engine)
        with banco.abrir_sessao(banco.criar_fabrica_sessoes(engine)) as sessao:
            for linha in semear(sessao, admin_email=args.admin_email, logo=logo):
                print("-", linha)
    finally:
        engine.dispose()
    if args.banco is None:
        print(f"\nBanco da demonstração: {BANCO_DEMONSTRACAO}")
        print("Para abrir o chat com ele (PowerShell):")
        print(f'  $env:DATABASE_URL="{url}"; python -m streamlit run chat_corporativo.py '
              "--server.address=127.0.0.1 --server.port=8501")
    return 0


if __name__ == "__main__":
    sys.exit(main())
