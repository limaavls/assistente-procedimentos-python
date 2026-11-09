from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from base_corporativa import (
    DocumentoCorporativoBusca,
    documentos_para_busca,
    mapa_fontes_corporativas,
    montar_base_corporativa,
)
from busca import buscar_por_pergunta
from busca_hibrida import buscar_hibrido
from busca_semantica import buscar_semantico


class ErroBuscaCorporativa(ValueError):
    """Erro controlado da busca corporativa."""


MODOS_BUSCA = {
    "palavras": buscar_por_pergunta,
    "semantica": buscar_semantico,
    "hibrida": buscar_hibrido,
}


@dataclass(frozen=True)
class ResultadoBuscaCorporativa:
    """
    Resultado completo da busca corporativa.

    resultados_busca mantém o contrato original
    dos motores existentes.

    fontes contém os metadados corporativos
    correspondentes aos Paths virtuais.
    """

    modo: str
    usuario_id: str

    resultados_busca: tuple[
        tuple,
        ...
    ]

    fontes: dict[
        str,
        DocumentoCorporativoBusca,
    ]


def validar_modo(
    modo: str,
) -> str:
    if not isinstance(
        modo,
        str,
    ):
        raise ErroBuscaCorporativa(
            "Modo de busca inválido."
        )

    modo = (
        modo.strip()
        .casefold()
    )

    if modo not in MODOS_BUSCA:
        raise ErroBuscaCorporativa(
            "Modo de busca não suportado."
        )

    return modo


def validar_pergunta(
    pergunta: str,
) -> str:
    if (
        not isinstance(
            pergunta,
            str,
        )
        or not pergunta.strip()
    ):
        raise ErroBuscaCorporativa(
            "Pergunta vazia."
        )

    return pergunta.strip()


def buscar_documentos_corporativos(
    sessao: Session,
    *,
    usuario_id: str,
    pergunta: str,
    modo: str,
) -> ResultadoBuscaCorporativa:
    """
    Executa busca somente sobre documentos:

    - da empresa do usuário;
    - permitidos pelas áreas;
    - ativos;
    - com versão vigente;
    - com texto extraído.
    """
    modo = validar_modo(
        modo
    )

    pergunta = validar_pergunta(
        pergunta
    )

    base = montar_base_corporativa(
        sessao,
        usuario_id=usuario_id,
    )

    fontes = (
        mapa_fontes_corporativas(
            base
        )
    )

    if not base:
        return ResultadoBuscaCorporativa(
            modo=modo,
            usuario_id=usuario_id,
            resultados_busca=(),
            fontes=fontes,
        )

    documentos = documentos_para_busca(
        base
    )

    funcao = MODOS_BUSCA[
        modo
    ]

    resultados = funcao(
        documentos,
        pergunta,
    )

    return ResultadoBuscaCorporativa(
        modo=modo,
        usuario_id=usuario_id,
        resultados_busca=tuple(
            resultados
        ),
        fontes=fontes,
    )


def metadados_do_resultado(
    resultado: ResultadoBuscaCorporativa,
) -> tuple[
    DocumentoCorporativoBusca,
    ...
]:
    """
    Retorna os metadados corporativos somente
    dos documentos realmente recuperados,
    preservando a ordem da busca.
    """
    encontrados = []
    vistos = set()

    for item in (
        resultado.resultados_busca
    ):
        if (
            not isinstance(
                item,
                tuple,
            )
            or not item
        ):
            raise ErroBuscaCorporativa(
                "Resultado de busca inválido."
            )

        caminho = item[
            0
        ]

        if not isinstance(
            caminho,
            Path,
        ):
            raise ErroBuscaCorporativa(
                "Fonte da busca inválida."
            )

        chave = str(
            caminho
        ).casefold()

        fonte = resultado.fontes.get(
            chave
        )

        if fonte is None:
            raise ErroBuscaCorporativa(
                "Fonte corporativa não encontrada."
            )

        if chave in vistos:
            continue

        vistos.add(
            chave
        )

        encontrados.append(
            fonte
        )

    return tuple(
        encontrados
    )