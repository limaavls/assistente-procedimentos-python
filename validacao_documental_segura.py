from dataclasses import dataclass

import seguranca_ia as sia


class ErroValidacaoDocumentalSegura(
    ValueError
):
    """
    Erro controlado da validação de segurança
    documental antes da persistência/publicação.
    """


@dataclass(
    frozen=True
)
class ResultadoValidacaoDocumento:
    """
    Resultado da análise de segurança de um
    documento antes de sua publicação.

    seguro:
        True quando nenhum trecho suspeito
        foi encontrado.

    alterado:
        True quando a sanitização removeu
        algum trecho.

    trechos_removidos:
        Quantidade de linhas neutralizadas.

    motivos:
        Motivos identificados pela camada
        de segurança.

    texto_sanitizado:
        Versão segura do texto para revisão.
    """

    seguro: bool
    alterado: bool
    trechos_removidos: int
    motivos: tuple[str, ...]
    texto_sanitizado: str


def validar_texto_documental(
    texto: str,
) -> ResultadoValidacaoDocumento:
    """
    Analisa um documento antes de salvar/publicar.

    Esta função não publica nem altera banco.

    Apenas informa:
    - se há conteúdo suspeito;
    - quantos trechos foram neutralizados;
    - quais motivos foram encontrados;
    - qual seria o texto sanitizado.
    """
    if (
        not isinstance(
            texto,
            str,
        )
        or not texto.strip()
    ):
        raise ErroValidacaoDocumentalSegura(
            "O texto do documento é obrigatório."
        )

    try:
        resultado = (
            sia.sanitizar_conteudo_documento(
                texto
            )
        )

    except sia.ErroSegurancaIA as erro:
        raise ErroValidacaoDocumentalSegura(
            str(
                erro
            )
        ) from erro

    seguro = (
        not resultado.alterado
    )

    return ResultadoValidacaoDocumento(
        seguro=seguro,
        alterado=resultado.alterado,
        trechos_removidos=(
            resultado.trechos_removidos
        ),
        motivos=resultado.motivos,
        texto_sanitizado=(
            resultado.texto_sanitizado
        ),
    )


def documento_pode_ser_publicado(
    texto: str,
) -> bool:
    """
    Retorna True somente quando nenhum trecho
    suspeito foi encontrado.
    """
    resultado = (
        validar_texto_documental(
            texto
        )
    )

    return resultado.seguro


def exigir_documento_seguro(
    texto: str,
) -> None:
    """
    Bloqueia publicação quando o documento
    contém conteúdo suspeito.

    A ideia é usar esta função no fluxo de
    publicação depois que validarmos os testes.
    """
    resultado = (
        validar_texto_documental(
            texto
        )
    )

    if not resultado.seguro:
        raise ErroValidacaoDocumentalSegura(
            (
                "O documento contém conteúdo "
                "potencialmente inseguro e precisa "
                "ser revisado antes da publicação."
            )
        )