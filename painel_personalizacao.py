"""
Tela de personalização da identidade da empresa (subetapa 8.8).

Mostrada no chat corporativo, que tem login real. A tela só aparece para
administradores, mas isso é apenas conveniência: quem autoriza é a camada
de persistência, que confere perfil e empresa do usuário a cada gravação.
"""

import streamlit as st

from datetime import timedelta

import automacoes_corporativas as ac
import banco
from configuracoes_corporativas import ConfiguracaoCorporativa, ErroConfiguracaoCorporativa
from controle_acesso import ErroAcesso
from logotipos_corporativos import LIMITE_BYTES, ErroLogotipo
from persistencia_configuracoes_corporativas import (
    obter_configuracao,
    obter_logotipo,
    remover_logotipo,
    salvar_configuracao,
    salvar_logotipo,
)

TIPOS_LOGOTIPO = ["png", "jpg", "jpeg", "webp"]
_ERROS_ESPERADOS = (ErroConfiguracaoCorporativa, ErroLogotipo, ErroAcesso)


def _executar(fabrica, acao, mensagem_sucesso: str) -> None:
    try:
        with banco.abrir_sessao(fabrica) as sessao:
            acao(sessao)
    except _ERROS_ESPERADOS as erro:
        # Mensagens desses erros são controladas e não expõem dados.
        st.error(str(erro))
    else:
        st.success(mensagem_sucesso)


def renderizar_personalizacao(fabrica, usuario_id: str) -> None:
    # Chaves com o usuário evitam vazar estado ao trocar de conta/empresa.
    prefixo = f"pers_{usuario_id}_"
    try:
        with banco.abrir_sessao(fabrica) as sessao:
            atual = obter_configuracao(sessao, usuario_id=usuario_id)
            logotipo = obter_logotipo(sessao, usuario_id=usuario_id)
    except ErroAcesso as erro:
        st.error(str(erro))
        return

    st.subheader("Logotipo")
    if logotipo:
        st.image(logotipo, width=160)
    else:
        st.caption("Nenhum logotipo cadastrado.")

    arquivo = st.file_uploader(
        "Novo logotipo (PNG, JPEG ou WebP, até 2 MB)",
        type=TIPOS_LOGOTIPO,
        key=prefixo + "arquivo",
    )
    if arquivo is not None and st.button("Enviar logotipo", key=prefixo + "enviar"):
        if arquivo.size > LIMITE_BYTES:  # antes de ler para a memória
            st.error("Logotipo excede o tamanho máximo de 2 MB.")
        else:
            dados = arquivo.getvalue()
            _executar(
                fabrica,
                lambda s: salvar_logotipo(s, usuario_id=usuario_id, dados=dados),
                "Logotipo atualizado.",
            )
    if logotipo and st.button("Remover logotipo", key=prefixo + "remover"):
        _executar(
            fabrica,
            lambda s: remover_logotipo(s, usuario_id=usuario_id),
            "Logotipo removido.",
        )

    st.subheader("Identidade")
    with st.form(prefixo + "form"):
        nome_comercial = st.text_input("Nome comercial", atual.nome_comercial)
        nome_assistente = st.text_input("Nome do assistente", atual.nome_assistente)
        cor_primaria = st.color_picker("Cor primária (títulos e botões)", atual.cor_primaria)
        cor_secundaria = st.color_picker("Cor secundária (fundo)", atual.cor_secundaria)
        cor_destaque = st.color_picker("Cor de destaque (links)", atual.cor_destaque)
        boas_vindas = st.text_area("Mensagem de boas-vindas", atual.mensagem_boas_vindas)
        descricao = st.text_area("Descrição", atual.descricao or "")
        fontes = st.checkbox("Mostrar fontes já expandidas", atual.fontes_expandidas)
        historico = st.checkbox("Mostrar perguntas anteriores por padrão", atual.historico_expandido)
        enviado = st.form_submit_button("Salvar identidade", type="primary")

    if enviado:
        try:
            nova = ConfiguracaoCorporativa(
                empresa_id=atual.empresa_id,
                nome_comercial=nome_comercial,
                nome_assistente=nome_assistente,
                cor_primaria=cor_primaria,
                cor_secundaria=cor_secundaria,
                cor_destaque=cor_destaque,
                mensagem_boas_vindas=boas_vindas,
                descricao=descricao,
                fontes_expandidas=fontes,
                historico_expandido=historico,
            )
        except ErroConfiguracaoCorporativa as erro:
            st.error(str(erro))
        else:
            _executar(
                fabrica,
                lambda s: salvar_configuracao(s, usuario_id=usuario_id, configuracao=nova),
                "Identidade salva.",
            )


VALIDADES_TOKEN = {"30 dias": 30, "90 dias": 90, "180 dias": 180, "365 dias": 365}
ROTULOS_ESCOPOS = {ac.ESCOPO_REVISOES: "Ler revisões vencidas", ac.ESCOPO_RASCUNHOS: "Criar rascunhos"}


def renderizar_tokens_automacao(fabrica, usuario_id: str) -> None:
    """Emissão e revogação de tokens do n8n. A autorização é revalidada no serviço."""
    prefixo = f"tok_{usuario_id}_"
    chave_novo = prefixo + "novo"
    st.subheader("Tokens de automação (n8n)")

    novo = st.session_state.get(chave_novo)
    if novo:
        st.warning("Copie o token agora: ele não será mostrado de novo.")
        st.code(novo, language=None)
        if st.button("Já copiei", key=prefixo + "copiei"):
            del st.session_state[chave_novo]
            st.rerun()

    try:
        with banco.abrir_sessao(fabrica) as sessao:
            tokens = ac.listar_tokens(sessao, usuario_id=usuario_id)
    except ErroAcesso as erro:
        st.error(str(erro))
        return

    if tokens:
        st.dataframe(
            [
                {
                    "Nome": t["nome"],
                    "Permissões": ", ".join(ROTULOS_ESCOPOS.get(e, e) for e in t["escopos"]),
                    "Expira (UTC)": t["expira_em_utc"].strftime("%d/%m/%Y"),
                    "Último uso (UTC)": t["ultimo_uso_em_utc"].strftime("%d/%m/%Y %H:%M") if t["ultimo_uso_em_utc"] else "-",
                    "Ativo": "Sim" if t["ativo"] else "Não",
                }
                for t in tokens
            ],
            hide_index=True,
        )
        ativos = {f"{t['nome']} (expira {t['expira_em_utc']:%d/%m/%Y})": t["id"] for t in tokens if t["ativo"]}
        if ativos:
            escolha = st.selectbox("Revogar token", list(ativos), key=prefixo + "revogar_escolha")
            if st.button("Revogar", key=prefixo + "revogar"):
                _executar(
                    fabrica,
                    lambda s: ac.revogar_token(s, usuario_id=usuario_id, token_id=ativos[escolha]),
                    "Token revogado.",
                )
    else:
        st.caption("Nenhum token emitido.")

    with st.form(prefixo + "form"):
        nome = st.text_input("Nome do token", placeholder="n8n - revisões vencidas")
        escopos = st.multiselect(
            "Permissões", list(ROTULOS_ESCOPOS), default=[ac.ESCOPO_REVISOES],
            format_func=ROTULOS_ESCOPOS.get,
        )
        validade = st.selectbox("Validade", list(VALIDADES_TOKEN), index=1)
        emitir = st.form_submit_button("Emitir token")

    if emitir:
        try:
            with banco.abrir_sessao(fabrica) as sessao:
                _, valor = ac.emitir_token(
                    sessao, usuario_id=usuario_id, nome=nome, escopos=set(escopos),
                    validade=timedelta(days=VALIDADES_TOKEN[validade]),
                )
        except (ErroAcesso, ValueError) as erro:
            st.error(str(erro))
        else:
            st.session_state[chave_novo] = valor
            st.rerun()
