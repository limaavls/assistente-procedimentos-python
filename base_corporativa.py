from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

import controle_acesso as ca
import governanca_documental as gd


class ErroBaseCorporativa(ValueError):
    """Erro controlado da base corporativa de busca."""


@dataclass(frozen=True)
class DocumentoCorporativoBusca:
    """
    Documento corporativo já autorizado e pronto
    para entrar no mecanismo de busca.
    """

    caminho_virtual: Path

    empresa_id: str
    documento_id: str
    versao_id: str

    codigo: str
    titulo: str
    tipo: str | None
    area: str | None

    numero_versao: int
    data_vigencia: date | None

    texto: str


def _nome_seguro(
    valor: str,
) -> str:
    """
    Gera nome estável para a fonte virtual.

    Não altera os dados reais do documento.
    Serve somente para compatibilidade com o
    contrato atual das buscas, que utiliza Path.
    """
    permitido = []

    for caractere in valor.strip():
        if (
            caractere.isalnum()
            or caractere
            in {
                "-",
                "_",
                ".",
            }
        ):
            permitido.append(
                caractere
            )

        else:
            permitido.append(
                "_"
            )

    resultado = "".join(
        permitido
    ).strip(
        "._"
    )

    return (
        resultado
        or "documento"
    )


def caminho_virtual_documento(
    *,
    codigo: str,
    numero_versao: int,
) -> Path:
    """
    Cria um Path virtual para manter compatibilidade
    com busca.py, busca_semantica.py e busca_hibrida.py.

    Exemplo:
        POP-001__v3.txt
    """
    if (
        not isinstance(
            codigo,
            str,
        )
        or not codigo.strip()
    ):
        raise ErroBaseCorporativa(
            "Código do documento inválido."
        )

    if (
        not isinstance(
            numero_versao,
            int,
        )
        or numero_versao < 1
    ):
        raise ErroBaseCorporativa(
            "Número da versão inválido."
        )

    return Path(
        (
            f"{_nome_seguro(codigo)}"
            f"__v{numero_versao}.txt"
        )
    )


def montar_base_corporativa(
    sessao: Session,
    *,
    usuario_id: str,
) -> tuple[
    DocumentoCorporativoBusca,
    ...
]:
    """
    Monta a base de conhecimento autorizada para
    um usuário.

    Regras:
    - usuário precisa estar ativo;
    - documento precisa pertencer à empresa do usuário;
    - permissões por área são respeitadas;
    - somente documentos ativos entram;
    - somente a versão vigente entra;
    - versões obsoletas e rascunhos nunca entram;
    - documento sem versão vigente não entra;
    - versão vigente sem texto extraído não entra.
    """
    usuario = ca.obter_usuario(
        sessao,
        usuario_id,
    )

    if not usuario.ativo:
        return ()

    documentos = (
        ca.listar_documentos_permitidos(
            sessao,
            usuario_id=usuario_id,
        )
    )

    base = []

    for documento in documentos:
        vigente = (
            gd.obter_versao_vigente(
                sessao,
                documento.id,
            )
        )

        if vigente is None:
            continue

        texto = (
            vigente.texto_extraido
            or ""
        ).strip()

        if not texto:
            continue

        area_nome = (
            documento.area.nome
            if documento.area
            is not None
            else None
        )

        base.append(
            DocumentoCorporativoBusca(
                caminho_virtual=(
                    caminho_virtual_documento(
                        codigo=documento.codigo,
                        numero_versao=(
                            vigente.numero
                        ),
                    )
                ),
                empresa_id=(
                    documento.empresa_id
                ),
                documento_id=(
                    documento.id
                ),
                versao_id=(
                    vigente.id
                ),
                codigo=(
                    documento.codigo
                ),
                titulo=(
                    documento.titulo
                ),
                tipo=(
                    documento.tipo
                ),
                area=area_nome,
                numero_versao=(
                    vigente.numero
                ),
                data_vigencia=(
                    vigente.data_vigencia
                ),
                texto=texto,
            )
        )

    base.sort(
        key=lambda item: (
            item.codigo.casefold(),
            item.numero_versao,
        )
    )

    return tuple(
        base
    )


def documentos_para_busca(
    base,
) -> list[
    tuple[
        Path,
        str,
    ]
]:
    """
    Converte a base corporativa para o contrato
    já utilizado pelos três mecanismos de busca.
    """
    resultado = []

    for item in base:
        if not isinstance(
            item,
            DocumentoCorporativoBusca,
        ):
            raise ErroBaseCorporativa(
                "Item incompatível na base corporativa."
            )

        resultado.append(
            (
                item.caminho_virtual,
                item.texto,
            )
        )

    return resultado


def mapa_fontes_corporativas(
    base,
) -> dict[
    str,
    DocumentoCorporativoBusca,
]:
    """
    Cria mapa entre o Path virtual usado na busca
    e os metadados corporativos reais.

    Isso será usado mais adiante para mostrar
    citações como:

        POP-001
        Higienização da Linha
        Versão 3
        Vigente desde 01/10/2026

    em vez de exibir somente F1/F2.
    """
    mapa = {}

    for item in base:
        if not isinstance(
            item,
            DocumentoCorporativoBusca,
        ):
            raise ErroBaseCorporativa(
                "Item incompatível na base corporativa."
            )

        chave = str(
            item.caminho_virtual
        ).casefold()

        if chave in mapa:
            raise ErroBaseCorporativa(
                "Duas fontes corporativas geraram "
                "o mesmo caminho virtual."
            )

        mapa[
            chave
        ] = item

    return mapa