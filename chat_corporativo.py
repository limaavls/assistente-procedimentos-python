import logging
import os

from pathlib import Path
from threading import Thread

import httpx
import streamlit as st

from dotenv import dotenv_values
from google.genai import errors

import autenticacao_corporativa as auth
import auditoria
import banco
import monitoramento_ia as mi
import persistencia_utilizacao_ia as pu

from assistente_corporativo import (
    ErroAssistenteCorporativo,
    executar_consulta_corporativa,
)
from busca_semantica import obter_indice
from configuracoes_corporativas import ConfiguracaoCorporativa
from identidade_corporativa import textos_identidade
from painel_personalizacao import renderizar_personalizacao
from persistencia_configuracoes_corporativas import (
    obter_configuracao,
    obter_logotipo,
)
from tema_corporativo import tema_css


BASE = Path(__file__).resolve().parent

LOGGER = logging.getLogger(__name__)

PASTA_DADOS = BASE / ".dados_corporativos"

BANCO_LOCAL = PASTA_DADOS / "assistente.db"


MODO_PALAVRAS = "Por palavras"

MODO_SEMANTICO = "Por significado (local)"

MODO_HIBRIDO = "Híbrida (palavras + significado)"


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

    database_url = banco.carregar_database_url(
        obrigatoria=False
    )

    if database_url is None:
        database_url = database_url_local()

    engine = banco.criar_engine_banco(
        database_url
    )

    banco.criar_tabelas(engine)

    return engine


@st.cache_resource
def obter_fabrica():

    return banco.criar_fabrica_sessoes(
        obter_engine()
    )


@st.cache_resource
def preparar_busca_semantica():
    """
    Carrega o modelo em segundo plano, enquanto a pessoa
    escreve a pergunta. Uma falha aqui só é registrada: a
    busca tenta de novo e mostra o erro.
    """
    def carregar():
        try:
            obter_indice()
        except Exception as erro:
            LOGGER.warning(
                "Modelo semântico não preparado: %s.",
                type(erro).__name__,
            )

    tarefa = Thread(
        target=carregar,
        daemon=True,
    )
    tarefa.start()
    return tarefa


def carregar_configuracao_ia():

    config = dotenv_values(
        BASE / ".env"
    )

    chave = (
        os.getenv("GEMINI_API_KEY")
        or config.get("GEMINI_API_KEY")
        or ""
    ).strip()

    modelo = (
        os.getenv("GEMINI_MODEL")
        or config.get("GEMINI_MODEL")
        or ""
    ).strip()

    return (
        chave,
        modelo or None,
    )


def claims_do_streamlit() -> dict:
    """
    Copia a identidade autenticada para
    uma estrutura Python comum.

    Nenhum token é persistido no banco.
    """

    return dict(st.user)


def listar_vinculos_identidade(
    fabrica,
    claims,
) -> tuple[auth.VinculoCorporativo, ...]:

    identidade = auth.identidade_de_claims(
        claims
    )

    with banco.abrir_sessao(
        fabrica
    ) as sessao:

        return auth.listar_vinculos_por_email(
            sessao,
            email=identidade.email,
        )


def selecionar_vinculo(
    vinculos,
    *,
    empresa_id: str | None = None,
) -> auth.VinculoCorporativo:

    vinculos = tuple(vinculos)

    if not vinculos:

        raise auth.ErroAutenticacaoCorporativa(
            "Seu e-mail não possui acesso ativo "
            "a nenhuma empresa cadastrada."
        )

    if len(vinculos) == 1:

        return vinculos[0]

    if empresa_id is None:

        raise auth.ErroAutenticacaoCorporativa(
            "Selecione a empresa que deseja acessar."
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
    secundária comprometa a resposta do usuário.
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

        LOGGER.warning(
            "Não foi possível registrar "
            "o evento de auditoria corporativa."
        )

        return False


def carregar_identidade(
    fabrica,
    usuario_id: str,
) -> tuple[ConfiguracaoCorporativa, bytes | None] | None:
    """
    Identidade visual da empresa do usuário.

    Falha aqui nunca bloqueia a consulta: devolve None
    e o chat usa a apresentação padrão.
    """

    try:

        with banco.abrir_sessao(
            fabrica
        ) as sessao:

            return (
                obter_configuracao(sessao, usuario_id=usuario_id),
                obter_logotipo(sessao, usuario_id=usuario_id),
            )

    except Exception:

        LOGGER.warning(
            "Não foi possível carregar a identidade "
            "visual corporativa; usando o padrão."
        )

        return None


def registrar_utilizacao_ia_segura(
    fabrica,
    *,
    empresa_id: str,
    usuario_id: str,
    chamada: mi.RegistroChamadaIA,
) -> bool:
    """
    Persiste uma chamada à IA em uma sessão
    independente da consulta principal.

    Uma falha de monitoramento não deve
    comprometer a resposta do usuário.

    Não registra mensagens brutas de erro
    no log técnico.
    """

    try:

        with banco.abrir_sessao(
            fabrica
        ) as sessao:

            pu.registrar_utilizacao_ia(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                chamada=chamada,
            )

        return True

    except Exception:

        LOGGER.warning(
            "Não foi possível persistir "
            "um registro de utilização da IA."
        )

        return False


def persistir_chamadas_monitoradas(
    fabrica,
    *,
    empresa_id: str,
    usuario_id: str,
    chamadas: list[mi.RegistroChamadaIA],
) -> int:
    """
    Persiste os registros capturados durante
    uma consulta corporativa.

    Cada chamada utiliza sua própria transação.

    Retorna a quantidade de registros
    gravados com sucesso.
    """

    quantidade_registrada = 0

    for chamada in chamadas:

        sucesso = registrar_utilizacao_ia_segura(
            fabrica,
            empresa_id=empresa_id,
            usuario_id=usuario_id,
            chamada=chamada,
        )

        if sucesso:

            quantidade_registrada += 1

    return quantidade_registrada


def executar_consulta_monitorada(
    fabrica,
    *,
    empresa_id: str,
    usuario_id: str,
    pergunta: str,
    modo: str,
    chave: str | None = None,
    modelo: str | None = None,
):
    """
    Executa uma consulta corporativa e captura
    os registros de utilização da IA.

    A sessão principal é encerrada antes de
    persistir os registros de monitoramento.

    O bloco finally preserva os registros
    capturados mesmo quando a consulta apresenta
    erro ou a resposta é rejeitada.

    A identidade deve ser obtida de um vínculo
    corporativo autenticado.
    """

    chamadas = []

    try:

        with banco.abrir_sessao(
            fabrica
        ) as sessao:

            pu.validar_empresa(
                sessao,
                empresa_id,
            )

            pu.validar_usuario(
                sessao,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
            )

            return executar_consulta_corporativa(
                sessao,
                usuario_id=usuario_id,
                pergunta=pergunta,
                modo=modo,
                chave=chave,
                modelo=modelo,
                ao_registrar_chamada=chamadas.append,
            )

    finally:

        if chamadas:

            quantidade = persistir_chamadas_monitoradas(
                fabrica,
                empresa_id=empresa_id,
                usuario_id=usuario_id,
                chamadas=chamadas,
            )

            if quantidade != len(chamadas):

                LOGGER.warning(
                    "Monitoramento incompleto: "
                    "%s de %s registros persistidos.",
                    quantidade,
                    len(chamadas),
                )


def registrar_login_uma_vez(
    fabrica,
    vinculo: auth.VinculoCorporativo,
) -> None:
    """
    Evita criar um novo registro de login
    a cada rerun do Streamlit.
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

    sucesso = registrar_auditoria_segura(
        fabrica,
        empresa_id=vinculo.empresa_id,
        usuario_id=vinculo.usuario_id,
        evento="login",
    )

    if sucesso:

        st.session_state[chave] = True


def executar_logout(
    fabrica,
    vinculo: auth.VinculoCorporativo,
) -> None:

    registrar_auditoria_segura(
        fabrica,
        empresa_id=vinculo.empresa_id,
        usuario_id=vinculo.usuario_id,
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
            "identificador": fonte.identificador,
            "codigo": fonte.codigo,
            "titulo": fonte.titulo,
            "versao": fonte.versao,
            "tipo": fonte.tipo,
            "area": fonte.area,

            "data_vigencia": (
                fonte.data_vigencia.isoformat()
                if fonte.data_vigencia
                else None
            ),

            "localizacao": fonte.localizacao,
            "trecho": fonte.trecho,
            "citacoes": list(fonte.citacoes),
        }

        for fonte
        in resultado.apresentacao.fontes
    ]

    return {
        "status": (
            resultado.apresentacao.status
        ),

        "mensagem_principal": (
            resultado.apresentacao
            .mensagem_principal
        ),

        "linhas_itens": list(
            resultado.apresentacao.linhas_itens
        ),

        "fontes": fontes,
    }


def renderizar_resposta_salva(
    dados,
    fontes_expandidas: bool = False,
):

    mensagem = (
        dados.get("mensagem_principal")
        or ""
    )

    if mensagem:

        st.write(mensagem)

    for linha in (
        dados.get("linhas_itens")
        or []
    ):

        st.markdown(linha)

    fontes = (
        dados.get("fontes")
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
            titulo,
            expanded=fontes_expandidas,
        ):

            if fonte.get("tipo"):

                st.write(
                    "Tipo:",
                    fonte["tipo"],
                )

            if fonte.get("area"):

                st.write(
                    "Área:",
                    fonte["area"],
                )

            vigencia = fonte.get(
                "data_vigencia"
            )

            st.write(
                "Vigência:",
                vigencia or "Não informada",
            )

            st.write(
                "Localização:",
                fonte.get("localizacao")
                or "Não informada",
            )

            st.caption(
                "Trecho validado:"
            )

            st.write(
                fonte.get("trecho")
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
        page_title="Assistente Corporativo",
        page_icon="🏢",
        layout="centered",
        initial_sidebar_state="expanded",
    )

    if not st.user.get("is_logged_in", False):

        tela_login()

        st.stop()

    fabrica = obter_fabrica()

    try:

        claims = claims_do_streamlit()

        identidade = auth.identidade_de_claims(
            claims
        )

        vinculos = listar_vinculos_identidade(
            fabrica,
            claims,
        )

    except auth.ErroAutenticacaoCorporativa as erro:

        st.error(str(erro))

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
        f"**Conta:** {identidade.email}"
    )

    if identidade.nome:

        st.sidebar.write(
            f"**Nome:** {identidade.nome}"
        )

    conversa_ativa = bool(
        estado["corp_historico"]
        or estado["corp_pendente"]
    )

    if len(vinculos) == 1:

        vinculo = vinculos[0]

    else:

        empresas_por_nome = {
            (
                f"{vinculo.empresa_nome} "
                f"({vinculo.empresa_slug})"
            ): vinculo
            for vinculo in vinculos
        }

        empresa_nome = st.sidebar.selectbox(
            "Empresa",
            list(
                empresas_por_nome.keys()
            ),
            key="corp_empresa_autenticada",
            disabled=conversa_ativa,
        )

        vinculo = empresas_por_nome[
            empresa_nome
        ]

    contexto_atual = (
        vinculo.empresa_id,
        vinculo.usuario_id,
    )

    contexto_anterior = estado.get(
        "corp_contexto_conversa"
    )

    if contexto_anterior != contexto_atual:

        if (
            contexto_anterior is not None
            or conversa_ativa
        ):

            limpar_conversa()

            conversa_ativa = False

        estado[
            "corp_contexto_conversa"
        ] = contexto_atual

    registrar_login_uma_vez(
        fabrica,
        vinculo,
    )

    modo_interface = st.sidebar.selectbox(
        "Modo de busca",
        list(MODOS_INTERFACE.keys()),
        key="corp_modo",
        disabled=conversa_ativa,
    )

    modo = MODOS_INTERFACE[
        modo_interface
    ]

    if modo != "palavras":

        preparar_busca_semantica()

    st.sidebar.divider()

    st.sidebar.write(
        f"**Empresa:** {vinculo.empresa_nome}"
    )

    st.sidebar.write(
        f"**Perfil:** {vinculo.perfil}"
    )

    if vinculo.areas:

        st.sidebar.write(
            "**Áreas:**"
        )

        for area_nome in vinculo.areas:

            st.sidebar.write(
                f"- {area_nome}"
            )

    elif vinculo.perfil != "administrador":

        st.sidebar.caption(
            "Usuário sem área vinculada. "
            "Acesso restrito a documentos gerais."
        )

    # Só conveniência visual: a gravação revalida perfil e empresa.
    if vinculo.perfil == "administrador":

        with st.sidebar.expander("Personalização"):

            renderizar_personalizacao(
                fabrica,
                vinculo.usuario_id,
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

    identidade = carregar_identidade(
        fabrica,
        vinculo.usuario_id,
    )

    configuracao = None

    if identidade is None:

        st.title(
            "🏢 Assistente Corporativo"
        )

    else:

        configuracao, logotipo = identidade

        textos = textos_identidade(
            configuracao
        )

        st.set_page_config(
            page_title=textos.titulo_pagina,
        )

        # CSS montado só de cores #RRGGBB validadas; nenhum texto da empresa.
        st.markdown(
            tema_css(configuracao),
            unsafe_allow_html=True,
        )

        if logotipo:

            st.image(
                logotipo,
                width=160,
            )

        st.title(
            textos.subtitulo
        )

        if textos.descricao:

            st.caption(
                textos.descricao
            )

    # Aviso de segurança fixo: não é personalizável.
    st.caption(
        "Respostas baseadas somente em documentos "
        "vigentes e permitidos para seu perfil."
    )

    st.info(
        f"Empresa: **{vinculo.empresa_nome}**  \n"
        f"Usuário: **{vinculo.nome}**  \n"
        f"Perfil: **{vinculo.perfil}**"
    )

    historico = estado[
        "corp_historico"
    ]

    fontes_expandidas = bool(
        configuracao
        and configuracao.fontes_expandidas
    )

    if not historico and configuracao is not None:

        with st.chat_message("assistant"):

            st.markdown(
                textos.boas_vindas
            )

    quantidade_anteriores = len(historico) - 1

    mostrar_anteriores = True

    if quantidade_anteriores > 0 and configuracao is not None:

        # Toggle em vez de expander: as fontes já usam expanders,
        # que não podem ser aninhados. Nada é removido da conversa.
        mostrar_anteriores = st.toggle(
            f"Mostrar perguntas anteriores ({quantidade_anteriores})",
            value=configuracao.historico_expandido,
            key=f"corp_mostrar_anteriores_{vinculo.usuario_id}",
        )

    for indice, turno in enumerate(historico):

        if indice < quantidade_anteriores and not mostrar_anteriores:

            continue

        with st.chat_message("user"):

            st.write(
                turno["pergunta"]
            )

        with st.chat_message("assistant"):

            renderizar_resposta_salva(
                turno["resposta"],
                fontes_expandidas,
            )

    pendente = estado[
        "corp_pendente"
    ]

    if pendente is None and len(historico) >= 10:

        st.warning(
            "Esta conversa atingiu o limite "
            "de 10 perguntas. "
            "Inicie uma nova conversa."
        )

        return

    # Sempre presente: sem este campo, o Streamlit volta a página ao topo.
    pergunta = st.chat_input(
        "Pergunte sobre os procedimentos "
        "da sua empresa",
        key="corp_entrada",
        disabled=pendente is not None,
    )

    if pendente is None:

        if pergunta:

            pergunta = pergunta.strip()

            if pergunta:

                avancar_autorizacao()

                estado["corp_pendente"] = {

                    "pergunta": pergunta,

                    "usuario_id": (
                        vinculo.usuario_id
                    ),

                    "empresa_id": (
                        vinculo.empresa_id
                    ),

                    "modo": modo,
                }

                st.rerun()

        return

    if (
        pendente["usuario_id"]
        != vinculo.usuario_id

        or pendente["empresa_id"]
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
        pendente["pergunta"]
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
        "Autorizo o envio dos trechos "
        "selecionados para a IA.",
        key=chave_checkbox,
    )

    coluna_1, coluna_2 = st.columns(2)

    with coluna_1:

        executar = st.button(
            "Consultar",
            type="primary",
            disabled=not autorizado,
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

    if not executar or not autorizado:

        return

    chave, modelo = carregar_configuracao_ia()

    if not chave:

        st.error(
            "GEMINI_API_KEY não foi configurada."
        )

        registrar_auditoria_segura(
            fabrica,
            empresa_id=vinculo.empresa_id,
            usuario_id=vinculo.usuario_id,
            evento="erro_consulta",
            pergunta=pendente["pergunta"],
            modo_busca=pendente["modo"],
            consultou_ia=False,
            detalhes="GEMINI_API_KEY ausente.",
        )

        return

    try:

        with st.spinner(
            "Consultando documentos autorizados..."
        ):

            resultado = executar_consulta_monitorada(
                fabrica,
                empresa_id=vinculo.empresa_id,
                usuario_id=vinculo.usuario_id,
                pergunta=pendente["pergunta"],
                modo=pendente["modo"],
                chave=chave,
                modelo=modelo,
            )

        resposta_historico = (
            historico_para_exibicao(
                resultado
            )
        )

        historico.append(
            {
                "pergunta": (
                    pendente["pergunta"]
                ),

                "resposta": resposta_historico,
            }
        )

        status_resposta = (
            resultado.apresentacao.status
        )

        evento_auditoria = (
            "consulta_sem_evidencia"
            if status_resposta == "sem_evidencia"
            else "consulta"
        )

        registrar_auditoria_segura(
            fabrica,
            empresa_id=vinculo.empresa_id,
            usuario_id=vinculo.usuario_id,
            evento=evento_auditoria,
            pergunta=pendente["pergunta"],
            modo_busca=pendente["modo"],
            status_resposta=status_resposta,
            consultou_ia=resultado.consultou_ia,
        )

        estado["corp_pendente"] = None

        avancar_autorizacao()

        st.rerun()

    except errors.APIError as erro:

        registrar_auditoria_segura(
            fabrica,
            empresa_id=vinculo.empresa_id,
            usuario_id=vinculo.usuario_id,
            evento="erro_consulta",
            pergunta=pendente["pergunta"],
            modo_busca=pendente["modo"],
            detalhes=(
                f"Erro da API Gemini ({erro.code})."
            ),
        )

        st.error(
            f"Erro da API Gemini ({erro.code})."
        )

    except httpx.HTTPError as erro:

        registrar_auditoria_segura(
            fabrica,
            empresa_id=vinculo.empresa_id,
            usuario_id=vinculo.usuario_id,
            evento="erro_consulta",
            pergunta=pendente["pergunta"],
            modo_busca=pendente["modo"],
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
        pu.ErroPersistenciaUtilizacaoIA,
    ) as erro:

        registrar_auditoria_segura(
            fabrica,
            empresa_id=vinculo.empresa_id,
            usuario_id=vinculo.usuario_id,
            evento="erro_consulta",
            pergunta=pendente["pergunta"],
            modo_busca=pendente["modo"],
            detalhes=(
                type(erro).__name__
            ),
        )

        st.error(str(erro))

    except ValueError as erro:

        registrar_auditoria_segura(
            fabrica,
            empresa_id=vinculo.empresa_id,
            usuario_id=vinculo.usuario_id,
            evento="erro_consulta",
            pergunta=pendente["pergunta"],
            modo_busca=pendente["modo"],
            detalhes=(
                type(erro).__name__
            ),
        )

        st.error(
            "Não foi possível validar "
            "a resposta da consulta."
        )

    except Exception as erro:

        registrar_auditoria_segura(
            fabrica,
            empresa_id=vinculo.empresa_id,
            usuario_id=vinculo.usuario_id,
            evento="erro_consulta",
            pergunta=pendente["pergunta"],
            modo_busca=pendente["modo"],
            detalhes=(
                type(erro).__name__
            ),
        )

        LOGGER.warning(
            "Erro inesperado no fluxo corporativo: %s.",
            type(erro).__name__,
        )

        st.error(
            "Ocorreu um erro inesperado "
            "durante a consulta corporativa."
        )


if __name__ == "__main__":

    main()