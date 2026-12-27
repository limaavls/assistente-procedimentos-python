from pathlib import Path
import streamlit as st
from sqlalchemy import select
import banco
import controle_acesso as ca
from acesso_painel_admin import (
    ErroAcessoPainel,
    autorizar_operador,
    carregar_operadores,
)
import governanca_documental as gd
import importacao_corporativa as ic
import painel_auditoria_corporativa as pac
import painel_metricas_corporativas as pmc
import validacao_documental_segura as vds
from modelos import (
    Area,
    Documento,
    Empresa,
    Usuario,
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


def listar_empresas(
    sessao,
):
    return tuple(
        sessao.scalars(
            select(
                Empresa
            ).order_by(
                Empresa.nome
            )
        ).all()
    )


def listar_areas(
    sessao,
    empresa_id,
):
    return tuple(
        sessao.scalars(
            select(
                Area
            ).where(
                Area.empresa_id
                == empresa_id
            ).order_by(
                Area.nome
            )
        ).all()
    )


def listar_usuarios(
    sessao,
    empresa_id,
):
    return tuple(
        sessao.scalars(
            select(
                Usuario
            ).where(
                Usuario.empresa_id
                == empresa_id
            ).order_by(
                Usuario.nome
            )
        ).all()
    )


def listar_documentos(
    sessao,
    empresa_id,
):
    return tuple(
        sessao.scalars(
            select(
                Documento
            ).where(
                Documento.empresa_id
                == empresa_id
            ).order_by(
                Documento.codigo
            )
        ).all()
    )


def selecionar_empresa(
    empresas,
):
    if not empresas:
        return None
    opcoes = {
        (
            f"{empresa.nome} "
            f"({empresa.slug})"
        ): empresa
        for empresa in empresas
    }
    escolha = st.selectbox(
        "Empresa ativa no painel",
        list(
            opcoes.keys()
        ),
        key="empresa_painel",
    )
    return opcoes[
        escolha
    ]


def limpar_previa_versao():
    st.session_state.pop(
        "previa_versao_corporativa",
        None,
    )
    st.session_state.pop(
        "previa_documento_id",
        None,
    )


def aba_empresas(
    fabrica,
):
    st.subheader(
        "Empresas"
    )
    with st.form(
        "form_empresa",
        clear_on_submit=True,
    ):
        nome = st.text_input(
            "Nome da empresa"
        )
        slug = st.text_input(
            "Identificador da empresa",
            help=(
                "Exemplo: empresa-exemplo"
            ),
        )
        enviar = st.form_submit_button(
            "Cadastrar empresa"
        )
    if enviar:
        try:
            nome_limpo = (
                nome.strip()
            )
            slug_limpo = (
                slug.strip()
                .casefold()
            )
            if (
                not nome_limpo
                or not slug_limpo
            ):
                raise ValueError(
                    "Nome e identificador "
                    "são obrigatórios."
                )
            with banco.abrir_sessao(
                fabrica
            ) as sessao:
                empresa = Empresa(
                    nome=nome_limpo,
                    slug=slug_limpo,
                )
                sessao.add(
                    empresa
                )
            st.success(
                "Empresa cadastrada."
            )
            st.rerun()
        except Exception as erro:
            st.error(
                f"Não foi possível cadastrar: {erro}"
            )
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        empresas = listar_empresas(
            sessao
        )
    if empresas:
        dados = [
            {
                "Nome": item.nome,
                "Slug": item.slug,
                "Ativa": (
                    "Sim"
                    if item.ativa
                    else "Não"
                ),
            }
            for item
            in empresas
        ]
        st.dataframe(
            dados,
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "Nenhuma empresa cadastrada."
        )


def aba_areas(
    fabrica,
    empresa,
):
    st.subheader(
        "Áreas"
    )
    if empresa is None:
        st.info(
            "Cadastre uma empresa primeiro."
        )
        return
    with st.form(
        "form_area",
        clear_on_submit=True,
    ):
        nome = st.text_input(
            "Nome da área"
        )
        descricao = st.text_area(
            "Descrição",
        )
        enviar = st.form_submit_button(
            "Cadastrar área"
        )
    if enviar:
        try:
            with banco.abrir_sessao(
                fabrica
            ) as sessao:
                gd.criar_area(
                    sessao,
                    empresa_id=(
                        empresa.id
                    ),
                    nome=nome,
                    descricao=descricao,
                )
            st.success(
                "Área cadastrada."
            )
            st.rerun()
        except Exception as erro:
            st.error(
                f"Não foi possível cadastrar: {erro}"
            )
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        areas = listar_areas(
            sessao,
            empresa.id,
        )
    if areas:
        dados = [
            {
                "Área": item.nome,
                "Descrição": (
                    item.descricao
                    or ""
                ),
                "Ativa": (
                    "Sim"
                    if item.ativa
                    else "Não"
                ),
            }
            for item
            in areas
        ]
        st.dataframe(
            dados,
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "Nenhuma área cadastrada."
        )


def aba_usuarios(
    fabrica,
    empresa,
):
    st.subheader(
        "Usuários"
    )
    if empresa is None:
        st.info(
            "Cadastre uma empresa primeiro."
        )
        return
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        areas = listar_areas(
            sessao,
            empresa.id,
        )
    areas_por_nome = {
        item.nome: item
        for item in areas
    }
    with st.form(
        "form_usuario",
        clear_on_submit=True,
    ):
        nome = st.text_input(
            "Nome do usuário"
        )
        email = st.text_input(
            "E-mail"
        )
        perfil = st.selectbox(
            "Perfil",
            [
                "colaborador",
                "gestor",
                "administrador",
            ],
        )
        areas_escolhidas = (
            st.multiselect(
                "Áreas",
                list(
                    areas_por_nome.keys()
                ),
            )
        )
        enviar = (
            st.form_submit_button(
                "Cadastrar usuário"
            )
        )
    if enviar:
        try:
            with banco.abrir_sessao(
                fabrica
            ) as sessao:
                usuario = (
                    ca.criar_usuario(
                        sessao,
                        empresa_id=(
                            empresa.id
                        ),
                        nome=nome,
                        email=email,
                        perfil=perfil,
                    )
                )
                for nome_area in (
                    areas_escolhidas
                ):
                    area = (
                        areas_por_nome[
                            nome_area
                        ]
                    )
                    ca.vincular_usuario_area(
                        sessao,
                        usuario_id=(
                            usuario.id
                        ),
                        area_id=(
                            area.id
                        ),
                    )
            st.success(
                "Usuário cadastrado."
            )
            st.rerun()
        except Exception as erro:
            st.error(
                f"Não foi possível cadastrar: {erro}"
            )
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        usuarios = listar_usuarios(
            sessao,
            empresa.id,
        )
        dados = []
        for usuario in usuarios:
            dados.append(
                {
                    "Nome": usuario.nome,
                    "E-mail": usuario.email,
                    "Perfil": usuario.perfil,
                    "Áreas": ", ".join(
                        area.nome
                        for area
                        in usuario.areas
                    ),
                    "Ativo": (
                        "Sim"
                        if usuario.ativo
                        else "Não"
                    ),
                }
            )
    if dados:
        st.dataframe(
            dados,
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "Nenhum usuário cadastrado."
        )


def aba_documentos(
    fabrica,
    empresa,
):
    st.subheader(
        "Documentos"
    )
    if empresa is None:
        st.info(
            "Cadastre uma empresa primeiro."
        )
        return
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        areas = listar_areas(
            sessao,
            empresa.id,
        )
    opcoes_area = {
        "Documento geral": None
    }
    for area in areas:
        opcoes_area[
            area.nome
        ] = area.id
    with st.form(
        "form_documento",
        clear_on_submit=True,
    ):
        codigo = st.text_input(
            "Código",
            placeholder="POP-001",
        )
        titulo = st.text_input(
            "Título"
        )
        tipo = st.text_input(
            "Tipo",
            placeholder=(
                "POP, IT, Política..."
            ),
        )
        descricao = st.text_area(
            "Descrição"
        )
        area_nome = st.selectbox(
            "Área",
            list(
                opcoes_area.keys()
            ),
        )
        enviar = (
            st.form_submit_button(
                "Cadastrar documento"
            )
        )
    if enviar:
        try:
            with banco.abrir_sessao(
                fabrica
            ) as sessao:
                gd.criar_documento(
                    sessao,
                    empresa_id=(
                        empresa.id
                    ),
                    codigo=codigo,
                    titulo=titulo,
                    tipo=tipo,
                    descricao=descricao,
                    area_id=(
                        opcoes_area[
                            area_nome
                        ]
                    ),
                )
            st.success(
                "Documento cadastrado."
            )
            st.rerun()
        except Exception as erro:
            st.error(
                f"Não foi possível cadastrar: {erro}"
            )
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        documentos = listar_documentos(
            sessao,
            empresa.id,
        )
        dados = []
        for documento in documentos:
            vigente = (
                gd.obter_versao_vigente(
                    sessao,
                    documento.id,
                )
            )
            dados.append(
                {
                    "Código": (
                        documento.codigo
                    ),
                    "Título": (
                        documento.titulo
                    ),
                    "Tipo": (
                        documento.tipo
                        or ""
                    ),
                    "Área": (
                        documento.area.nome
                        if documento.area
                        else "Geral"
                    ),
                    "Versão vigente": (
                        vigente.numero
                        if vigente
                        else "-"
                    ),
                    "Status": (
                        "Vigente"
                        if vigente
                        else "Sem versão vigente"
                    ),
                }
            )
    if dados:
        st.dataframe(
            dados,
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "Nenhum documento cadastrado."
        )


def processar_upload_versao(
    arquivo,
    *,
    documento_id: str,
):
    """
    Extrai localmente o arquivo e salva a prévia
    na sessão do Streamlit.
    """
    if arquivo is None:
        raise ic.ErroImportacaoCorporativa(
            "Selecione um arquivo."
        )
    dados = arquivo.getvalue()
    previa = (
        ic.preparar_previa_versao(
            arquivo.name,
            dados,
        )
    )
    st.session_state[
        "previa_versao_corporativa"
    ] = previa
    st.session_state[
        "previa_documento_id"
    ] = documento_id
    return previa


def obter_previa_documento(
    documento_id: str,
):
    """
    Evita reaproveitar uma prévia quando o usuário
    troca o documento selecionado.
    """
    previa_id = (
        st.session_state.get(
            "previa_documento_id"
        )
    )
    if previa_id != documento_id:
        limpar_previa_versao()
        return None
    return st.session_state.get(
        "previa_versao_corporativa"
    )


def analisar_versao_para_publicacao(
    versao,
):
    """
    Analisa previamente uma versão no painel.
    A governança documental continua sendo a
    autoridade final no momento da publicação.
    Esta função existe para antecipar o aviso
    ao administrador antes do clique.
    """
    texto = (
        versao.texto_extraido
        or ""
    )
    return vds.validar_texto_documental(
        texto
    )


def aba_versoes(
    fabrica,
    empresa,
):
    st.subheader(
        "Versões dos documentos"
    )
    if empresa is None:
        st.info(
            "Cadastre uma empresa primeiro."
        )
        return
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        documentos = listar_documentos(
            sessao,
            empresa.id,
        )
    if not documentos:
        st.info(
            "Cadastre um documento primeiro."
        )
        return
    documentos_por_nome = {
        (
            f"{item.codigo} — "
            f"{item.titulo}"
        ): item
        for item in documentos
    }
    nome_documento = st.selectbox(
        "Documento",
        list(
            documentos_por_nome.keys()
        ),
        key="documento_versoes",
    )
    documento = (
        documentos_por_nome[
            nome_documento
        ]
    )
    previa = obter_previa_documento(
        documento.id
    )
    st.markdown(
        "### Nova versão"
    )
    arquivo = st.file_uploader(
        "Arquivo do documento",
        type=list(
            ic.tipos_upload_streamlit()
        ),
        key=(
            f"upload_versao_"
            f"{documento.id}"
        ),
        help=(
            "Formatos aceitos: TXT, PDF, DOCX "
            "e imagens compatíveis com OCR."
        ),
    )
    coluna_extrair, coluna_limpar = (
        st.columns(
            [
                1,
                1,
            ]
        )
    )
    with coluna_extrair:
        extrair = st.button(
            "Extrair e revisar",
            key=(
                "extrair_versao_"
                f"{documento.id}"
            ),
            type="primary",
        )
    with coluna_limpar:
        limpar = st.button(
            "Limpar prévia",
            key=(
                "limpar_versao_"
                f"{documento.id}"
            ),
        )
    if limpar:
        limpar_previa_versao()
        st.rerun()
    if extrair:
        try:
            previa = (
                processar_upload_versao(
                    arquivo,
                    documento_id=(
                        documento.id
                    ),
                )
            )
            st.success(
                "Texto extraído com sucesso."
            )
        except (
            ic.ErroImportacaoCorporativa
        ) as erro:
            st.error(
                str(
                    erro
                )
            )
    previa = obter_previa_documento(
        documento.id
    )
    if previa is not None:
        st.markdown(
            "#### Prévia da extração"
        )
        resumo_1, resumo_2, resumo_3 = (
            st.columns(
                3
            )
        )
        resumo_1.metric(
            "Arquivo",
            previa.nome_arquivo,
        )
        resumo_2.metric(
            "Tamanho",
            (
                f"{previa.tamanho_bytes / 1024:.1f} KiB"
            ),
        )
        resumo_3.metric(
            "OCR",
            (
                "Utilizado"
                if previa.usou_ocr
                else "Não utilizado"
            ),
        )
        if previa.usou_ocr:
            st.warning(
                "Parte do conteúdo foi extraída por OCR. "
                "Revise atentamente números, nomes, datas "
                "e valores antes de publicar."
            )
        texto_revisado = st.text_area(
            "Texto extraído",
            value=(
                previa.texto_extraido
            ),
            height=320,
            key=(
                "texto_revisado_"
                f"{documento.id}"
            ),
            help=(
                "Você pode corrigir o texto antes "
                "de criar a versão."
            ),
        )
        with st.form(
            (
                "form_versao_"
                f"{documento.id}"
            ),
            clear_on_submit=False,
        ):
            responsavel = st.text_input(
                "Responsável pelo documento"
            )
            aprovador = st.text_input(
                "Aprovador"
            )
            observacoes = st.text_area(
                "Observações"
            )
            criar = (
                st.form_submit_button(
                    "Criar versão como rascunho"
                )
            )
        if criar:
            try:
                texto_limpo = (
                    texto_revisado.strip()
                )
                if not texto_limpo:
                    raise ValueError(
                        "O texto da versão não pode ficar vazio."
                    )
                with banco.abrir_sessao(
                    fabrica
                ) as sessao:
                    versao = (
                        gd.criar_nova_versao(
                            sessao,
                            documento_id=(
                                documento.id
                            ),
                            nome_arquivo=(
                                previa.nome_arquivo
                            ),
                            texto_extraido=(
                                texto_limpo
                            ),
                            responsavel=(
                                responsavel
                            ),
                            aprovador=(
                                aprovador
                            ),
                            observacoes=(
                                observacoes
                            ),
                        )
                    )
                    numero = (
                        versao.numero
                    )
                limpar_previa_versao()
                st.success(
                    (
                        "Versão "
                        f"{numero} criada como rascunho."
                    )
                )
                st.rerun()
            except Exception as erro:
                st.error(
                    f"Não foi possível criar: {erro}"
                )
    st.divider()
    st.markdown(
        "### Histórico"
    )
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        versoes = (
            gd.listar_versoes(
                sessao,
                documento.id,
            )
        )
    if not versoes:
        st.info(
            "Nenhuma versão cadastrada."
        )
        return
    dados = [
        {
            "Versão": item.numero,
            "Status": item.status,
            "Arquivo": (
                item.nome_arquivo
                or ""
            ),
            "Responsável": (
                item.responsavel
                or ""
            ),
            "Aprovador": (
                item.aprovador
                or ""
            ),
            "Vigência": (
                item.data_vigencia.strftime(
                    "%d/%m/%Y"
                )
                if item.data_vigencia
                else ""
            ),
        }
        for item in versoes
    ]
    st.dataframe(
        dados,
        width="stretch",
        hide_index=True,
    )
    rascunhos = [
        item
        for item in versoes
        if item.status
        == "rascunho"
    ]
    if rascunhos:
        st.markdown(
            "#### Publicação"
        )
        opcoes = {
            (
                f"Versão {item.numero}"
            ): item
            for item
            in rascunhos
        }
        escolha = st.selectbox(
            "Versão a publicar",
            list(
                opcoes.keys()
            ),
            key=(
                "publicar_versao_"
                f"{documento.id}"
            ),
        )
        versao_escolhida = (
            opcoes[
                escolha
            ]
        )
        analise_publicacao = None
        erro_validacao = None
        try:
            analise_publicacao = (
                analisar_versao_para_publicacao(
                    versao_escolhida
                )
            )
        except (
            vds.ErroValidacaoDocumentalSegura
        ) as erro:
            erro_validacao = str(
                erro
            )
        publicacao_segura = (
            analise_publicacao is not None
            and analise_publicacao.seguro
            and erro_validacao is None
        )
        if erro_validacao is not None:
            st.error(
                (
                    "Esta versão não pode ser publicada: "
                    f"{erro_validacao}"
                )
            )
        elif analise_publicacao is not None:
            if analise_publicacao.seguro:
                st.success(
                    (
                        "Validação de segurança concluída. "
                        "Nenhum trecho suspeito foi detectado."
                    )
                )
            else:
                st.warning(
                    (
                        "A versão contém conteúdo "
                        "potencialmente inseguro e precisa "
                        "ser revisada antes da publicação. "
                        f"Trechos detectados: "
                        f"{analise_publicacao.trechos_removidos}."
                    )
                )
                if analise_publicacao.motivos:
                    st.caption(
                        (
                            "Motivos detectados: "
                            + ", ".join(
                                analise_publicacao.motivos
                            )
                        )
                    )
                with st.expander(
                    "Visualizar prévia sanitizada"
                ):
                    st.code(
                        analise_publicacao.texto_sanitizado,
                        language=None,
                    )
        confirmar = st.checkbox(
            (
                "Confirmo que revisei o conteúdo "
                "e desejo torná-lo vigente."
            ),
            key=(
                "confirmar_publicacao_"
                f"{documento.id}"
            ),
            disabled=(
                not publicacao_segura
            ),
        )
        publicar = st.button(
            "Publicar como vigente",
            type="primary",
            disabled=(
                not confirmar
                or not publicacao_segura
            ),
            key=(
                "botao_publicar_"
                f"{documento.id}"
            ),
        )
        if publicar:
            try:
                with banco.abrir_sessao(
                    fabrica
                ) as sessao:
                    gd.publicar_versao(
                        sessao,
                        versao_id=(
                            opcoes[
                                escolha
                            ].id
                        ),
                    )
                st.success(
                    "Versão publicada como vigente."
                )
                st.rerun()
            except Exception as erro:
                st.error(
                    (
                        "Não foi possível publicar: "
                        f"{erro}"
                    )
                )


def exigir_operador():
    """
    Interrompe a página para quem não é operador da plataforma.

    Nada do painel (nem a lista de empresas) é carregado antes daqui.
    """
    if not st.user.get("is_logged_in", False):
        st.title(
            "🏢 Administração Corporativa"
        )
        st.caption(
            "Acesso restrito aos operadores da plataforma."
        )
        st.button(
            "Entrar com Google",
            type="primary",
            on_click=st.login,
        )
        st.stop()
    try:
        identidade = autorizar_operador(
            dict(st.user),
            carregar_operadores(BASE),
        )
    except ErroAcessoPainel as erro:
        st.error(
            str(erro)
        )
        st.button(
            "Sair",
            on_click=st.logout,
        )
        st.stop()
    st.sidebar.write(
        f"**Operador:** {identidade.email}"
    )
    st.sidebar.button(
        "Sair",
        on_click=st.logout,
        key="admin_logout",
    )
    return identidade


def main():
    st.set_page_config(
        page_title=(
            "Administração Corporativa"
        ),
        page_icon="🏢",
        layout="wide",
    )
    exigir_operador()
    st.title(
        "🏢 Administração Corporativa"
    )
    st.caption(
        "Gerenciamento de empresas, áreas, usuários, "
        "documentos, versões, auditoria e métricas."
    )
    fabrica = obter_fabrica()
    with banco.abrir_sessao(
        fabrica
    ) as sessao:
        empresas = listar_empresas(
            sessao
        )
    empresa_selecionada = (
        selecionar_empresa(
            empresas
        )
    )
    if empresa_selecionada:
        st.info(
            (
                "Empresa selecionada: "
                f"{empresa_selecionada.nome}"
            )
        )
    abas = st.tabs(
        [
            "Empresas",
            "Áreas",
            "Usuários",
            "Documentos",
            "Versões",
            "Auditoria",
            "Métricas e Indicadores",
        ]
    )
    with abas[0]:
        aba_empresas(
            fabrica
        )
    with abas[1]:
        aba_areas(
            fabrica,
            empresa_selecionada,
        )
    with abas[2]:
        aba_usuarios(
            fabrica,
            empresa_selecionada,
        )
    with abas[3]:
        aba_documentos(
            fabrica,
            empresa_selecionada,
        )
    with abas[4]:
        aba_versoes(
            fabrica,
            empresa_selecionada,
        )
    with abas[5]:
        pac.renderizar_painel_auditoria(
            fabrica
        )
    with abas[6]:
        pmc.renderizar_painel_metricas(
            fabrica,
            empresa_selecionada,
        )


if __name__ == "__main__":
    main()
