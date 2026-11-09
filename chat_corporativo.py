import os
from pathlib import Path

import httpx
import streamlit as st
from dotenv import dotenv_values
from google.genai import errors

import autenticacao_corporativa as auth
import auditoria
import banco

from assistente_corporativo import (
    ErroAssistenteCorporativo,
    executar_consulta_corporativa,
)


BASE = Path(__file__).resolve().parent

PASTA_DADOS = (
    BASE
    / ".dados_corporativos"
)

BANCO_LOCAL = (
    PASTA_DADOS
    / "assistente.db"
)


MODO_PALAVRAS = "Por palavras"
MODO_SEMANTICO = "Por significado (local)"
MODO_HIBRIDO = (
    "Híbrida (palavras + significado)"
)

MODOS_INTERFACE = {
    MODO_PALAVRAS: "palavras",
    MODO_SEMANTICO: "semantica",
    MODO_HIBRIDO: "hibrida",
}


def database_url_local() -> str:
    PASTA_DADOS.mkdir(
        parents=True,
        exist_ok=True,
    )

    return (
        "sqlite:///"
        + BANCO_LOCAL.as_posix()
    )


@st.cache_resource
def obter_engine():
    database_url = (
        banco.carregar_database_url(
            obrigatoria=False
        )
    )

    if database_url is None:
        database_url = (
            database_url_local()
        )

    engine = (
        banco.criar_engine_banco(
            database_url
        )
    )

    banco.criar_tabelas(
        engine
    )

    return engine


@st.cache_resource
def obter_fabrica():
    return banco.criar_fabrica_sessoes(
        obter_engine()
    )


def carregar_configuracao_ia():
    config = dotenv_values(
        BASE
        / ".env"
    )

    chave = (
        os.getenv(
            "GEMINI_API_KEY"
        )
        or config.get(
            "GEMINI_API_KEY"
        )
        or ""
    ).strip()

    modelo = (
        os.getenv(
            "GEMINI_MODEL"
        )
        or config.get(
            "GEMINI_MODEL"
        )
        or ""
    ).strip()

    return (
        chave,
        modelo
        or None,
    )


def claims_do_streamlit() -> dict:
    """
    Copia a identidade autenticada para
    uma estrutura Python comum.

    Nenhum token é persistido no banco.
    """
    return dict(
        st.user
    )


def listar_vinculos_identidade(
    fabrica,
    claims,
) -> tuple[
    auth.VinculoCorporativo,
    ...
]:
    identidade = (
        auth.identidade_de_claims(
            claims
        )
    )

    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        return (
            auth.listar_vinculos_por_email(
                sessao,
                email=identidade.email,
            )
        )


def selecionar_vinculo(
    vinculos,
    *,
    empresa_id: str | None = None,
) -> auth.VinculoCorporativo:
    vinculos = tuple(
        vinculos
    )

    if not vinculos:
        raise (
            auth.ErroAutenticacaoCorporativa(
                "Seu e-mail não possui acesso ativo "
                "a nenhuma empresa cadastrada."
            )
        )

    if len(
        vinculos
    ) == 1:
        return vinculos[
            0
        ]

    if empresa_id is None:
        raise (
            auth.ErroAutenticacaoCorporativa(
                "Selecione a empresa que deseja acessar."
            )
        )

    return auth.localizar_vinculo(
        vinculos,
        empresa_id=empresa_id,
    )


def registrar_auditoria_segura(
    fabrica,
    *,
    empresa_id: str,
    usuario_id: str | None,
    evento: str,
    pergunta: str | None = None,
    modo_busca: str | None = None,
    status_resposta: str | None = None,
    consultou_ia: bool | None = None,
    detalhes: str | None = None,
) -> bool:
    """
    Registra auditoria sem permitir que uma falha
    secundária de log derrube a resposta do usuário.

    Retorna True quando gravou e False quando
    houve erro no registro.
    """
    try:
        with banco.abrir_sessao(
            fabrica
        ) as sessao:
            auditoria.registrar_evento(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                evento=evento,
                pergunta=pergunta,
                modo_busca=modo_busca,
                status_resposta=status_resposta,
                consultou_ia=consultou_ia,
                detalhes=detalhes,
            )

        return True

    except Exception:
        return False


def registrar_login_uma_vez(
    fabrica,
    vinculo: auth.VinculoCorporativo,
) -> None:
    """
    Evita criar um novo registro de login
    a cada rerun do Streamlit.

    O registro é feito uma vez por combinação
    usuário + empresa nesta sessão do navegador.
    """
    chave = (
        "corp_login_auditado_"
        f"{vinculo.usuario_id}_"
        f"{vinculo.empresa_id}"
    )

    if st.session_state.get(
        chave,
        False,
    ):
        return

    sucesso = (
        registrar_auditoria_segura(
            fabrica,
            empresa_id=(
                vinculo.empresa_id
            ),
            usuario_id=(
                vinculo.usuario_id
            ),
            evento="login",
        )
    )

    if sucesso:
        st.session_state[
            chave
        ] = True


def executar_logout(
    fabrica,
    vinculo: auth.VinculoCorporativo,
) -> None:
    """
    Registra logout antes de encerrar
    a autenticação Streamlit.
    """
    registrar_auditoria_segura(
        fabrica,
        empresa_id=(
            vinculo.empresa_id
        ),
        usuario_id=(
            vinculo.usuario_id
        ),
        evento="logout",
    )

    limpar_conversa()

    st.logout()


def avancar_autorizacao():
    st.session_state[
        "corp_autorizacao_nonce"
    ] = (
        st.session_state.get(
            "corp_autorizacao_nonce",
            0,
        )
        + 1
    )


def limpar_conversa():
    st.session_state[
        "corp_historico"
    ] = []

    st.session_state[
        "corp_pendente"
    ] = None

    avancar_autorizacao()


def cancelar_pergunta():
    st.session_state[
        "corp_pendente"
    ] = None

    avancar_autorizacao()


def historico_para_exibicao(
    resultado,
):
    fontes = [
        {
            "identificador": (
                fonte.identificador
            ),
            "codigo": (
                fonte.codigo
            ),
            "titulo": (
                fonte.titulo
            ),
            "versao": (
                fonte.versao
            ),
            "tipo": (
                fonte.tipo
            ),
            "area": (
                fonte.area
            ),
            "data_vigencia": (
                fonte.data_vigencia.isoformat()
                if fonte.data_vigencia
                else None
            ),
            "localizacao": (
                fonte.localizacao
            ),
            "trecho": (
                fonte.trecho
            ),
            "citacoes": list(
                fonte.citacoes
            ),
        }
        for fonte
        in resultado.apresentacao.fontes
    ]

    return {
        "status": (
            resultado
            .apresentacao
            .status
        ),
        "mensagem_principal": (
            resultado
            .apresentacao
            .mensagem_principal
        ),
        "linhas_itens": list(
            resultado
            .apresentacao
            .linhas_itens
        ),
        "fontes": fontes,
    }


def renderizar_resposta_salva(
    dados,
):
    mensagem = (
        dados.get(
            "mensagem_principal"
        )
        or ""
    )

    if mensagem:
        st.write(
            mensagem
        )

    for linha in (
        dados.get(
            "linhas_itens"
        )
        or []
    ):
        st.markdown(
            linha
        )

    fontes = (
        dados.get(
            "fontes"
        )
        or []
    )

    if not fontes:
        return

    st.markdown(
        "#### Fontes utilizadas"
    )

    for fonte in fontes:
        titulo = (
            f"{fonte['codigo']} — "
            f"{fonte['titulo']} "
            f"(v{fonte['versao']})"
        )

        with st.expander(
            titulo
        ):
            if fonte.get(
                "tipo"
            ):
                st.write(
                    "Tipo:",
                    fonte[
                        "tipo"
                    ],
                )

            if fonte.get(
                "area"
            ):
                st.write(
                    "Área:",
                    fonte[
                        "area"
                    ],
                )

            vigencia = (
                fonte.get(
                    "data_vigencia"
                )
            )

            st.write(
                "Vigência:",
                (
                    vigencia
                    or "Não informada"
                ),
            )

            st.write(
                "Localização:",
                fonte.get(
                    "localizacao"
                )
                or "Não informada",
            )

            st.caption(
                "Trecho validado:"
            )

            st.write(
                fonte.get(
                    "trecho"
                )
                or ""
            )


def tela_login():
    st.title(
        "🏢 Assistente Corporativo"
    )

    st.caption(
        "Acesse com sua conta corporativa "
        "para consultar os procedimentos autorizados."
    )

    st.info(
        "O login identifica quem você é. "
        "As permissões são definidas pela empresa."
    )

    st.button(
        "Entrar com Google",
        type="primary",
        on_click=st.login,
        use_container_width=True,
    )


def main():
    st.set_page_config(
        page_title=(
            "Assistente Corporativo"
        ),
        page_icon="🏢",
        layout="centered",
        initial_sidebar_state=(
            "expanded"
        ),
    )

    if not st.user.is_logged_in:
        tela_login()

        st.stop()

    fabrica = obter_fabrica()

    try:
        claims = claims_do_streamlit()

        identidade = (
            auth.identidade_de_claims(
                claims
            )
        )

        vinculos = (
            listar_vinculos_identidade(
                fabrica,
                claims,
            )
        )

    except (
        auth.ErroAutenticacaoCorporativa
    ) as erro:
        st.error(
            str(
                erro
            )
        )

        st.caption(
            "Entre em contato com o administrador "
            "da empresa para solicitar acesso."
        )

        st.button(
            "Sair",
            on_click=st.logout,
        )

        st.stop()

    if not vinculos:
        st.error(
            "Seu e-mail não possui acesso ativo "
            "a nenhuma empresa cadastrada."
        )

        st.write(
            f"E-mail autenticado: "
            f"**{identidade.email}**"
        )

        st.button(
            "Sair",
            on_click=st.logout,
        )

        st.stop()

    estado = st.session_state

    estado.setdefault(
        "corp_historico",
        [],
    )

    estado.setdefault(
        "corp_pendente",
        None,
    )

    estado.setdefault(
        "corp_autorizacao_nonce",
        0,
    )

    st.sidebar.header(
        "Acesso corporativo"
    )

    st.sidebar.write(
        f"**Conta:** "
        f"{identidade.email}"
    )

    if identidade.nome:
        st.sidebar.write(
            f"**Nome:** "
            f"{identidade.nome}"
        )

    conversa_ativa = bool(
        estado[
            "corp_historico"
        ]
        or estado[
            "corp_pendente"
        ]
    )

    if len(
        vinculos
    ) == 1:
        vinculo = (
            vinculos[
                0
            ]
        )

    else:
        empresas_por_nome = {
            (
                vinculo
                .empresa_nome
            ): vinculo
            for vinculo
            in vinculos
        }

        empresa_nome = (
            st.sidebar.selectbox(
                "Empresa",
                list(
                    empresas_por_nome.keys()
                ),
                key=(
                    "corp_empresa_autenticada"
                ),
                disabled=(
                    conversa_ativa
                ),
            )
        )

        vinculo = (
            empresas_por_nome[
                empresa_nome
            ]
        )

    registrar_login_uma_vez(
        fabrica,
        vinculo,
    )

    modo_interface = (
        st.sidebar.selectbox(
            "Modo de busca",
            list(
                MODOS_INTERFACE.keys()
            ),
            key="corp_modo",
            disabled=(
                conversa_ativa
            ),
        )
    )

    modo = MODOS_INTERFACE[
        modo_interface
    ]

    st.sidebar.divider()

    st.sidebar.write(
        f"**Empresa:** "
        f"{vinculo.empresa_nome}"
    )

    st.sidebar.write(
        f"**Perfil:** "
        f"{vinculo.perfil}"
    )

    if vinculo.areas:
        st.sidebar.write(
            "**Áreas:**"
        )

        for area_nome in (
            vinculo.areas
        ):
            st.sidebar.write(
                f"- {area_nome}"
            )

    elif (
        vinculo.perfil
        != "administrador"
    ):
        st.sidebar.caption(
            "Usuário sem área vinculada. "
            "Acesso restrito a documentos gerais."
        )

    st.sidebar.divider()

    if st.sidebar.button(
        "Nova conversa",
        key="corp_nova_conversa",
    ):
        limpar_conversa()

        st.rerun()

    if st.sidebar.button(
        "Sair",
        key="corp_logout",
        use_container_width=True,
    ):
        executar_logout(
            fabrica,
            vinculo,
        )

        st.stop()

    st.title(
        "🏢 Assistente Corporativo"
    )

    st.caption(
        "Respostas baseadas somente em documentos "
        "vigentes e permitidos para seu perfil."
    )

    st.info(
        (
            f"Empresa: "
            f"**{vinculo.empresa_nome}**  \n"
            f"Usuário: "
            f"**{vinculo.nome}**  \n"
            f"Perfil: "
            f"**{vinculo.perfil}**"
        )
    )

    historico = estado[
        "corp_historico"
    ]

    for turno in historico:
        with st.chat_message(
            "user"
        ):
            st.write(
                turno[
                    "pergunta"
                ]
            )

        with st.chat_message(
            "assistant"
        ):
            renderizar_resposta_salva(
                turno[
                    "resposta"
                ]
            )

    pendente = estado[
        "corp_pendente"
    ]

    if pendente is None:
        if len(
            historico
        ) >= 10:
            st.warning(
                "Esta conversa atingiu o limite "
                "de 10 perguntas. "
                "Inicie uma nova conversa."
            )

            return

        pergunta = st.chat_input(
            "Pergunte sobre os procedimentos "
            "da sua empresa"
        )

        if pergunta:
            pergunta = (
                pergunta.strip()
            )

            if pergunta:
                avancar_autorizacao()

                estado[
                    "corp_pendente"
                ] = {
                    "pergunta": (
                        pergunta
                    ),
                    "usuario_id": (
                        vinculo
                        .usuario_id
                    ),
                    "empresa_id": (
                        vinculo
                        .empresa_id
                    ),
                    "modo": modo,
                }

                st.rerun()

        return

    if (
        pendente[
            "usuario_id"
        ]
        != vinculo.usuario_id
        or pendente[
            "empresa_id"
        ]
        != vinculo.empresa_id
    ):
        cancelar_pergunta()

        st.warning(
            "O contexto da sessão mudou. "
            "Envie a pergunta novamente."
        )

        return

    st.markdown(
        "### Pergunta pendente"
    )

    st.write(
        pendente[
            "pergunta"
        ]
    )

    st.caption(
        "Antes de consultar a IA, o sistema filtrará "
        "a base por empresa, usuário, permissões "
        "e somente versões vigentes."
    )

    chave_checkbox = (
        "corp_autoriza_widget_"
        f"{estado['corp_autorizacao_nonce']}"
    )

    autorizado = st.checkbox(
        (
            "Autorizo o envio dos trechos "
            "selecionados para a IA."
        ),
        key=(
            chave_checkbox
        ),
    )

    coluna_1, coluna_2 = (
        st.columns(
            2
        )
    )

    with coluna_1:
        executar = st.button(
            "Consultar",
            type="primary",
            disabled=(
                not autorizado
            ),
            key="corp_executar",
        )

    with coluna_2:
        cancelar = st.button(
            "Cancelar",
            key="corp_cancelar",
        )

    if cancelar:
        cancelar_pergunta()

        st.rerun()

    if not executar:
        return

    chave, modelo = (
        carregar_configuracao_ia()
    )

    if not chave:
        st.error(
            "GEMINI_API_KEY não foi configurada."
        )

        registrar_auditoria_segura(
            fabrica,
            empresa_id=(
                vinculo.empresa_id
            ),
            usuario_id=(
                vinculo.usuario_id
            ),
            evento="erro_consulta",
            pergunta=(
                pendente[
                    "pergunta"
                ]
            ),
            modo_busca=(
                pendente[
                    "modo"
                ]
            ),
            detalhes=(
                "GEMINI_API_KEY ausente."
            ),
        )

        return

    try:
        with st.spinner(
            "Consultando documentos autorizados..."
        ):
            with banco.abrir_sessao(
                fabrica
            ) as sessao:
                resultado = (
                    executar_consulta_corporativa(
                        sessao,
                        usuario_id=(
                            vinculo
                            .usuario_id
                        ),
                        pergunta=(
                            pendente[
                                "pergunta"
                            ]
                        ),
                        modo=(
                            pendente[
                                "modo"
                            ]
                        ),
                        chave=chave,
                        modelo=modelo,
                    )
                )

        resposta_historico = (
            historico_para_exibicao(
                resultado
            )
        )

        historico.append(
            {
                "pergunta": (
                    pendente[
                        "pergunta"
                    ]
                ),
                "resposta": (
                    resposta_historico
                ),
            }
        )

        with banco.abrir_sessao(
            fabrica
        ) as sessao:
            auditoria.registrar_consulta(
                sessao,
                empresa_id=(
                    vinculo.empresa_id
                ),
                usuario_id=(
                    vinculo.usuario_id
                ),
                pergunta=(
                    pendente[
                        "pergunta"
                    ]
                ),
                modo_busca=(
                    pendente[
                        "modo"
                    ]
                ),
                status_resposta=(
                    resultado
                    .apresentacao
                    .status
                ),
                consultou_ia=(
                    resultado
                    .consultou_ia
                ),
            )

        estado[
            "corp_pendente"
        ] = None

        avancar_autorizacao()

        st.rerun()

    except errors.APIError as erro:
        registrar_auditoria_segura(
            fabrica,
            empresa_id=(
                vinculo.empresa_id
            ),
            usuario_id=(
                vinculo.usuario_id
            ),
            evento="erro_consulta",
            pergunta=(
                pendente[
                    "pergunta"
                ]
            ),
            modo_busca=(
                pendente[
                    "modo"
                ]
            ),
            detalhes=(
                f"Erro da API Gemini ({erro.code})."
            ),
        )

        st.error(
            (
                "Erro da API Gemini "
                f"({erro.code})."
            )
        )

    except httpx.HTTPError as erro:
        registrar_auditoria_segura(
            fabrica,
            empresa_id=(
                vinculo.empresa_id
            ),
            usuario_id=(
                vinculo.usuario_id
            ),
            evento="erro_consulta",
            pergunta=(
                pendente[
                    "pergunta"
                ]
            ),
            modo_busca=(
                pendente[
                    "modo"
                ]
            ),
            detalhes=(
                f"Falha de conexão: "
                f"{type(erro).__name__}."
            ),
        )

        st.error(
            "Falha de conexão com a API."
        )

    except (
        ErroAssistenteCorporativo,
        auth.ErroAutenticacaoCorporativa,
        ValueError,
    ) as erro:
        registrar_auditoria_segura(
            fabrica,
            empresa_id=(
                vinculo.empresa_id
            ),
            usuario_id=(
                vinculo.usuario_id
            ),
            evento="erro_consulta",
            pergunta=(
                pendente[
                    "pergunta"
                ]
            ),
            modo_busca=(
                pendente[
                    "modo"
                ]
            ),
            detalhes=(
                str(
                    erro
                )
            ),
        )

        st.error(
            str(
                erro
            )
        )

    except Exception as erro:
        registrar_auditoria_segura(
            fabrica,
            empresa_id=(
                vinculo.empresa_id
            ),
            usuario_id=(
                vinculo.usuario_id
            ),
            evento="erro_consulta",
            pergunta=(
                pendente[
                    "pergunta"
                ]
            ),
            modo_busca=(
                pendente[
                    "modo"
                ]
            ),
            detalhes=(
                f"{type(erro).__name__}: {erro}"
            ),
        )

        st.error(
            (
                "Erro inesperado no fluxo corporativo: "
                f"{type(erro).__name__}: {erro}"
            )
        )


if __name__ == "__main__":
    main()