from dataclasses import dataclass
from datetime import date

from base_corporativa import (
    DocumentoCorporativoBusca,
)
from busca_corporativa import (
    ResultadoBuscaCorporativa,
)
from citacoes import (
    ApresentacaoResposta,
    FonteApresentada,
)


class ErroCitacaoCorporativa(ValueError):
    """Erro controlado da apresentação corporativa."""


@dataclass(frozen=True)
class FonteCorporativaApresentada:
    """
    Fonte validada enriquecida com metadados
    empresariais do documento.
    """

    identificador: str

    codigo: str
    titulo: str
    versao: int

    area: str | None
    tipo: str | None

    data_vigencia: date | None

    localizacao: str
    trecho: str

    citacoes: tuple[
        str,
        ...
    ]


@dataclass(frozen=True)
class ApresentacaoCorporativa:
    """
    Resposta pronta para apresentação empresarial.
    """

    status: str

    mensagem_principal: str

    linhas_itens: tuple[
        str,
        ...
    ]

    fontes: tuple[
        FonteCorporativaApresentada,
        ...
    ]


def _chave_documento(
    valor: str,
) -> str:
    if (
        not isinstance(
            valor,
            str,
        )
        or not valor.strip()
    ):
        raise ErroCitacaoCorporativa(
            "Nome de documento inválido."
        )

    return (
        valor.strip()
        .casefold()
    )


def _mapa_metadados(
    resultado_busca: ResultadoBuscaCorporativa,
) -> dict[
    str,
    DocumentoCorporativoBusca,
]:
    """
    Converte o mapa corporativo da busca em um mapa
    simples por nome virtual do documento.
    """
    if not isinstance(
        resultado_busca,
        ResultadoBuscaCorporativa,
    ):
        raise ErroCitacaoCorporativa(
            "Resultado de busca corporativa inválido."
        )

    mapa = {}

    for item in (
        resultado_busca.fontes.values()
    ):
        chave = (
            item.caminho_virtual.name
            .casefold()
        )

        if chave in mapa:
            raise ErroCitacaoCorporativa(
                "Fonte corporativa duplicada."
            )

        mapa[
            chave
        ] = item

    return mapa


def enriquecer_fonte(
    fonte: FonteApresentada,
    *,
    mapa: dict[
        str,
        DocumentoCorporativoBusca,
    ],
) -> FonteCorporativaApresentada:
    """
    Liga uma FonteApresentada já validada
    aos metadados corporativos reais.
    """
    if not isinstance(
        fonte,
        FonteApresentada,
    ):
        raise ErroCitacaoCorporativa(
            "Fonte apresentada inválida."
        )

    chave = _chave_documento(
        fonte.documento
    )

    corporativa = mapa.get(
        chave
    )

    if corporativa is None:
        raise ErroCitacaoCorporativa(
            (
                "A fonte validada não possui "
                "metadados corporativos."
            )
        )

    return FonteCorporativaApresentada(
        identificador=(
            fonte.identificador
        ),
        codigo=(
            corporativa.codigo
        ),
        titulo=(
            corporativa.titulo
        ),
        versao=(
            corporativa.numero_versao
        ),
        area=(
            corporativa.area
        ),
        tipo=(
            corporativa.tipo
        ),
        data_vigencia=(
            corporativa.data_vigencia
        ),
        localizacao=(
            fonte.localizacao
        ),
        trecho=(
            fonte.trecho
        ),
        citacoes=tuple(
            fonte.citacoes
        ),
    )


def montar_apresentacao_corporativa(
    apresentacao: ApresentacaoResposta,
    resultado_busca: ResultadoBuscaCorporativa,
) -> ApresentacaoCorporativa:
    """
    Enriquece somente fontes que já passaram
    pela validação local de citações.

    Nenhuma nova evidência é criada aqui.
    """
    if not isinstance(
        apresentacao,
        ApresentacaoResposta,
    ):
        raise ErroCitacaoCorporativa(
            "Apresentação de resposta inválida."
        )

    mapa = _mapa_metadados(
        resultado_busca
    )

    fontes = []

    for fonte in (
        apresentacao.fontes_citadas
    ):
        fontes.append(
            enriquecer_fonte(
                fonte,
                mapa=mapa,
            )
        )

    return ApresentacaoCorporativa(
        status=(
            apresentacao.status
        ),
        mensagem_principal=(
            apresentacao.mensagem_principal
            or ""
        ),
        linhas_itens=tuple(
            apresentacao.linhas_itens
        ),
        fontes=tuple(
            fontes
        ),
    )


def formatar_data_vigencia(
    valor: date | None,
) -> str:
    if valor is None:
        return "Não informada"

    return valor.strftime(
        "%d/%m/%Y"
    )


def formatar_fonte_corporativa(
    fonte: FonteCorporativaApresentada,
) -> str:
    """
    Produz bloco textual profissional para
    exibição no chat/interface.
    """
    if not isinstance(
        fonte,
        FonteCorporativaApresentada,
    ):
        raise ErroCitacaoCorporativa(
            "Fonte corporativa inválida."
        )

    linhas = [
        (
            f"{fonte.codigo} — "
            f"{fonte.titulo}"
        ),
        (
            f"Versão: "
            f"{fonte.versao}"
        ),
    ]

    if fonte.tipo:
        linhas.append(
            f"Tipo: {fonte.tipo}"
        )

    if fonte.area:
        linhas.append(
            f"Área: {fonte.area}"
        )

    linhas.append(
        (
            "Vigente desde: "
            f"{formatar_data_vigencia(
                fonte.data_vigencia
            )}"
        )
    )

    if fonte.localizacao:
        linhas.append(
            (
                "Localização: "
                f"{fonte.localizacao}"
            )
        )

    return "\n".join(
        linhas
    )


def formatar_fontes_corporativas(
    apresentacao: ApresentacaoCorporativa,
) -> tuple[
    str,
    ...
]:
    """
    Formata todas as fontes de uma resposta.
    """
    if not isinstance(
        apresentacao,
        ApresentacaoCorporativa,
    ):
        raise ErroCitacaoCorporativa(
            "Apresentação corporativa inválida."
        )

    return tuple(
        formatar_fonte_corporativa(
            fonte
        )
        for fonte
        in apresentacao.fontes
    )