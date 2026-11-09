from dataclasses import dataclass

from sqlalchemy.orm import Session

import seguranca_ia as sia

from busca_corporativa import (
    ResultadoBuscaCorporativa,
    buscar_documentos_corporativos,
)
from citacoes_corporativas import (
    ApresentacaoCorporativa,
    montar_apresentacao_corporativa,
)
from consulta_ia import (
    MODELO_PADRAO,
    gerar_resposta,
    preparar_pacote,
)


MENSAGEM_SEM_EVIDENCIA = (
    "Não encontrei essa informação "
    "nos documentos vigentes disponíveis "
    "para o seu perfil."
)


class ErroAssistenteCorporativo(
    ValueError
):
    """
    Erro controlado do fluxo corporativo.
    """


@dataclass(
    frozen=True
)
class ResultadoConsultaCorporativa:
    """
    Resultado completo de uma consulta empresarial.

    consultou_ia:
        True quando Gemini foi chamada.

        False quando o sistema conseguiu encerrar
        localmente, por exemplo por ausência de
        documentos autorizados relevantes.
    """

    usuario_id: str
    pergunta: str
    modo: str

    consultou_ia: bool

    resultado_busca: (
        ResultadoBuscaCorporativa
    )

    apresentacao: (
        ApresentacaoCorporativa
    )


def validar_chave(
    chave: str,
) -> str:
    if (
        not isinstance(
            chave,
            str,
        )
        or not chave.strip()
    ):
        raise ErroAssistenteCorporativo(
            "A chave da API é obrigatória."
        )

    return chave.strip()


def validar_modelo(
    modelo: str | None,
) -> str:
    if modelo is None:
        return MODELO_PADRAO

    if (
        not isinstance(
            modelo,
            str,
        )
        or not modelo.strip()
    ):
        raise ErroAssistenteCorporativo(
            "Modelo de IA inválido."
        )

    return modelo.strip()


def validar_pergunta_segura(
    pergunta: str,
) -> str:
    """
    Valida a entrada do usuário antes de qualquer
    busca ou chamada externa.
    """
    if (
        not isinstance(
            pergunta,
            str,
        )
        or not pergunta.strip()
    ):
        raise ErroAssistenteCorporativo(
            "A pergunta é obrigatória."
        )

    pergunta_limpa = (
        pergunta.strip()
    )

    try:
        sia.validar_pergunta_usuario(
            pergunta_limpa
        )

    except sia.ErroSegurancaIA as erro:
        raise ErroAssistenteCorporativo(
            str(
                erro
            )
        ) from erro

    return pergunta_limpa


def extrair_texto_resultado_busca(
    resultado,
) -> str | None:
    """
    Extrai o texto de um resultado de busca conhecido.

    Contrato principal:

        (Path, texto)

    Também aceita listas e objetos com atributos
    textuais conhecidos.
    """
    if isinstance(
        resultado,
        (
            tuple,
            list,
        ),
    ):
        if (
            len(
                resultado
            )
            >= 2
            and isinstance(
                resultado[
                    1
                ],
                str,
            )
        ):
            return resultado[
                1
            ]

    for atributo in (
        "texto",
        "conteudo",
        "texto_extraido",
        "trecho",
    ):
        valor = getattr(
            resultado,
            atributo,
            None,
        )

        if isinstance(
            valor,
            str,
        ):
            return valor

    return None


def substituir_texto_resultado_busca(
    resultado,
    novo_texto: str,
):
    """
    Cria cópia do resultado contendo o texto
    sanitizado.

    Somente estruturas explicitamente conhecidas
    podem ser modificadas.
    """
    if isinstance(
        resultado,
        tuple,
    ):
        if (
            len(
                resultado
            )
            >= 2
            and isinstance(
                resultado[
                    1
                ],
                str,
            )
        ):
            valores = list(
                resultado
            )

            valores[
                1
            ] = novo_texto

            return tuple(
                valores
            )

    if isinstance(
        resultado,
        list,
    ):
        if (
            len(
                resultado
            )
            >= 2
            and isinstance(
                resultado[
                    1
                ],
                str,
            )
        ):
            valores = list(
                resultado
            )

            valores[
                1
            ] = novo_texto

            return valores

    for atributo in (
        "texto",
        "conteudo",
        "texto_extraido",
        "trecho",
    ):
        if isinstance(
            getattr(
                resultado,
                atributo,
                None,
            ),
            str,
        ):
            raise ErroAssistenteCorporativo(
                "O formato do resultado de busca "
                "não permite substituição segura "
                "do conteúdo sanitizado."
            )

    raise ErroAssistenteCorporativo(
        "Formato de resultado de busca "
        "não reconhecido pela camada de segurança."
    )


def texto_sanitizado_tem_evidencia(
    texto: str,
) -> bool:
    """
    Verifica se restou conteúdo utilizável depois
    da neutralização.
    """
    if not isinstance(
        texto,
        str,
    ):
        return False

    texto_util = texto.replace(
        sia.MARCADOR_TRECHO_NEUTRALIZADO,
        " ",
    )

    texto_util = (
        texto_util.strip()
    )

    if not texto_util:
        return False

    return any(
        caractere.isalnum()
        for caractere
        in texto_util
    )


def sanitizar_documentos_recuperados(
    resultados,
) -> tuple[
    tuple,
    int,
]:
    """
    Sanitiza todos os resultados antes do envio à IA.

    Política fail-closed:

    - resultado sem texto reconhecível:
      bloqueado;

    - resultado com texto suspeito:
      sanitizado;

    - resultado que fica sem evidência:
      descartado;

    - nenhum resultado seguro restante:
      consulta bloqueada.
    """
    resultados_seguros = []

    total_trechos_removidos = 0

    quantidade_recebida = 0

    for resultado in resultados:
        quantidade_recebida += 1

        texto = (
            extrair_texto_resultado_busca(
                resultado
            )
        )

        if texto is None:
            raise ErroAssistenteCorporativo(
                (
                    "A consulta foi interrompida porque "
                    "um resultado de busca possui formato "
                    "não reconhecido pela camada de segurança."
                )
            )

        try:
            sanitizacao = (
                sia.sanitizar_conteudo_documento(
                    texto
                )
            )

        except sia.ErroSegurancaIA as erro:
            raise ErroAssistenteCorporativo(
                (
                    "A consulta foi interrompida porque "
                    "um dos documentos autorizados não "
                    "pôde ser analisado com segurança."
                )
            ) from erro

        total_trechos_removidos += (
            sanitizacao
            .trechos_removidos
        )

        if not texto_sanitizado_tem_evidencia(
            sanitizacao.texto_sanitizado
        ):
            continue

        if sanitizacao.alterado:
            resultado_seguro = (
                substituir_texto_resultado_busca(
                    resultado,
                    sanitizacao.texto_sanitizado,
                )
            )

        else:
            resultado_seguro = (
                resultado
            )

        resultados_seguros.append(
            resultado_seguro
        )

    if (
        quantidade_recebida
        and not resultados_seguros
    ):
        raise ErroAssistenteCorporativo(
            (
                "A consulta foi interrompida porque "
                "os documentos recuperados continham "
                "somente conteúdo potencialmente inseguro."
            )
        )

    return (
        tuple(
            resultados_seguros
        ),
        total_trechos_removidos,
    )


def validar_documentos_recuperados(
    resultados,
) -> None:
    """
    Compatibilidade com chamadas anteriores.

    Aplica a mesma política fail-closed da
    sanitização principal.
    """
    sanitizar_documentos_recuperados(
        resultados
    )


def montar_pergunta_segura(
    pergunta: str,
) -> str:
    """
    Acrescenta regras fixas de segurança à
    solicitação enviada para o modelo.
    """
    regras = (
        sia.instrucoes_fixas_seguranca()
    )

    return (
        f"{regras}\n\n"
        "PERGUNTA DO USUÁRIO:\n"
        f"{pergunta}"
    )


def apresentacao_sem_evidencia(
) -> ApresentacaoCorporativa:
    """
    Resposta local quando nenhum documento
    autorizado foi recuperado.
    """
    return ApresentacaoCorporativa(
        status="sem_evidencia",
        mensagem_principal=(
            MENSAGEM_SEM_EVIDENCIA
        ),
        linhas_itens=(),
        fontes=(),
    )


def executar_consulta_corporativa(
    sessao: Session,
    *,
    usuario_id: str,
    pergunta: str,
    modo: str,
    chave: str | None = None,
    modelo: str | None = None,
) -> ResultadoConsultaCorporativa:
    """
    Executa o fluxo corporativo completo.

    Ordem:

        segurança da pergunta
        ↓
        usuário
        ↓
        empresa / permissões
        ↓
        documentos vigentes
        ↓
        busca
        ↓
        validação estrutural dos resultados
        ↓
        sanitização
        ↓
        preparação F1/F2/F3
        ↓
        regras fixas
        ↓
        Gemini
        ↓
        validação local
        ↓
        citações corporativas

    Nenhum formato desconhecido de conteúdo
    documental pode seguir para a IA.
    """
    pergunta_limpa = (
        validar_pergunta_segura(
            pergunta
        )
    )

    resultado_busca = (
        buscar_documentos_corporativos(
            sessao,
            usuario_id=usuario_id,
            pergunta=pergunta_limpa,
            modo=modo,
        )
    )

    if not (
        resultado_busca
        .resultados_busca
    ):
        return ResultadoConsultaCorporativa(
            usuario_id=usuario_id,
            pergunta=pergunta_limpa,
            modo=resultado_busca.modo,
            consultou_ia=False,
            resultado_busca=(
                resultado_busca
            ),
            apresentacao=(
                apresentacao_sem_evidencia()
            ),
        )

    (
        resultados_sanitizados,
        total_trechos_removidos,
    ) = (
        sanitizar_documentos_recuperados(
            resultado_busca
            .resultados_busca
        )
    )

    if not resultados_sanitizados:
        raise ErroAssistenteCorporativo(
            (
                "A consulta foi interrompida porque "
                "não restou conteúdo documental seguro."
            )
        )

    chave = validar_chave(
        chave
        or ""
    )

    modelo = validar_modelo(
        modelo
    )

    pacote = preparar_pacote(
        list(
            resultados_sanitizados
        )
    )

    pergunta_segura = (
        montar_pergunta_segura(
            pergunta_limpa
        )
    )

    if total_trechos_removidos:
        pergunta_segura = (
            f"{pergunta_segura}\n\n"
            "AVISO DE SEGURANÇA:\n"
            "Um ou mais trechos documentais foram "
            "neutralizados automaticamente antes "
            "desta consulta. Trechos marcados como "
            f"{sia.MARCADOR_TRECHO_NEUTRALIZADO} "
            "não podem ser usados como evidência."
        )

    apresentacao_validada = (
        gerar_resposta(
            pergunta_segura,
            pacote,
            chave,
            modelo,
        )
    )

    apresentacao_corporativa = (
        montar_apresentacao_corporativa(
            apresentacao_validada,
            resultado_busca,
        )
    )

    return ResultadoConsultaCorporativa(
        usuario_id=usuario_id,
        pergunta=pergunta_limpa,
        modo=resultado_busca.modo,
        consultou_ia=True,
        resultado_busca=resultado_busca,
        apresentacao=(
            apresentacao_corporativa
        ),
    )