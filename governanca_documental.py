from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import validacao_documental_segura as vds

from modelos import (
    Area,
    Documento,
    Empresa,
    VersaoDocumento,
)


class ErroGovernanca(ValueError):
    """Erro controlado das regras documentais."""


def _texto_obrigatorio(
    valor: str,
    *,
    campo: str,
) -> str:
    if (
        not isinstance(
            valor,
            str,
        )
        or not valor.strip()
    ):
        raise ErroGovernanca(
            f"{campo} é obrigatório."
        )

    return valor.strip()


def obter_empresa(
    sessao: Session,
    empresa_id: str,
) -> Empresa:
    empresa = sessao.get(
        Empresa,
        empresa_id,
    )

    if empresa is None:
        raise ErroGovernanca(
            "Empresa não encontrada."
        )

    return empresa


def obter_area(
    sessao: Session,
    area_id: str,
) -> Area:
    area = sessao.get(
        Area,
        area_id,
    )

    if area is None:
        raise ErroGovernanca(
            "Área não encontrada."
        )

    return area


def obter_documento(
    sessao: Session,
    documento_id: str,
) -> Documento:
    documento = sessao.get(
        Documento,
        documento_id,
    )

    if documento is None:
        raise ErroGovernanca(
            "Documento não encontrado."
        )

    return documento


def obter_versao(
    sessao: Session,
    versao_id: str,
) -> VersaoDocumento:
    versao = sessao.get(
        VersaoDocumento,
        versao_id,
    )

    if versao is None:
        raise ErroGovernanca(
            "Versão não encontrada."
        )

    return versao


def criar_area(
    sessao: Session,
    *,
    empresa_id: str,
    nome: str,
    descricao: str | None = None,
) -> Area:
    empresa = obter_empresa(
        sessao,
        empresa_id,
    )

    if not empresa.ativa:
        raise ErroGovernanca(
            "Não é possível criar área em empresa inativa."
        )

    nome = _texto_obrigatorio(
        nome,
        campo="Nome da área",
    )

    existente = sessao.scalar(
        select(
            Area
        ).where(
            Area.empresa_id
            == empresa_id,
            func.lower(
                Area.nome
            )
            == nome.casefold(),
        )
    )

    if existente is not None:
        raise ErroGovernanca(
            "Já existe uma área com esse nome "
            "nesta empresa."
        )

    area = Area(
        empresa_id=empresa_id,
        nome=nome,
        descricao=(
            descricao.strip()
            if isinstance(
                descricao,
                str,
            )
            and descricao.strip()
            else None
        ),
    )

    sessao.add(
        area
    )

    sessao.flush()

    return area


def criar_documento(
    sessao: Session,
    *,
    empresa_id: str,
    codigo: str,
    titulo: str,
    area_id: str | None = None,
    tipo: str | None = None,
    descricao: str | None = None,
) -> Documento:
    empresa = obter_empresa(
        sessao,
        empresa_id,
    )

    if not empresa.ativa:
        raise ErroGovernanca(
            "Não é possível criar documento "
            "em empresa inativa."
        )

    codigo = _texto_obrigatorio(
        codigo,
        campo="Código do documento",
    )

    titulo = _texto_obrigatorio(
        titulo,
        campo="Título do documento",
    )

    if area_id is not None:
        area = obter_area(
            sessao,
            area_id,
        )

        if (
            area.empresa_id
            != empresa_id
        ):
            raise ErroGovernanca(
                "A área pertence a outra empresa."
            )

        if not area.ativa:
            raise ErroGovernanca(
                "A área está inativa."
            )

    existente = sessao.scalar(
        select(
            Documento
        ).where(
            Documento.empresa_id
            == empresa_id,
            func.lower(
                Documento.codigo
            )
            == codigo.casefold(),
        )
    )

    if existente is not None:
        raise ErroGovernanca(
            "Já existe um documento com esse código "
            "nesta empresa."
        )

    documento = Documento(
        empresa_id=empresa_id,
        area_id=area_id,
        codigo=codigo,
        titulo=titulo,
        tipo=(
            tipo.strip()
            if isinstance(
                tipo,
                str,
            )
            and tipo.strip()
            else None
        ),
        descricao=(
            descricao.strip()
            if isinstance(
                descricao,
                str,
            )
            and descricao.strip()
            else None
        ),
    )

    sessao.add(
        documento
    )

    sessao.flush()

    return documento


def proximo_numero_versao(
    sessao: Session,
    documento_id: str,
) -> int:
    obter_documento(
        sessao,
        documento_id,
    )

    maior = sessao.scalar(
        select(
            func.max(
                VersaoDocumento.numero
            )
        ).where(
            VersaoDocumento.documento_id
            == documento_id
        )
    )

    if maior is None:
        return 1

    return int(
        maior
    ) + 1


def criar_nova_versao(
    sessao: Session,
    *,
    documento_id: str,
    nome_arquivo: str | None = None,
    texto_extraido: str | None = None,
    responsavel: str | None = None,
    aprovador: str | None = None,
    data_revisao_prevista: date | None = None,
    observacoes: str | None = None,
) -> VersaoDocumento:
    """
    Cria uma nova versão sempre como rascunho.

    Rascunhos podem conter conteúdo ainda não
    revisado. A validação obrigatória de segurança
    ocorre no momento da publicação.
    """
    documento = obter_documento(
        sessao,
        documento_id,
    )

    if not documento.ativo:
        raise ErroGovernanca(
            "Não é possível criar versão "
            "de documento inativo."
        )

    numero = proximo_numero_versao(
        sessao,
        documento_id,
    )

    versao = VersaoDocumento(
        documento_id=documento_id,
        numero=numero,
        status="rascunho",
        nome_arquivo=nome_arquivo,
        texto_extraido=texto_extraido,
        responsavel=responsavel,
        aprovador=aprovador,
        data_revisao_prevista=(
            data_revisao_prevista
        ),
        observacoes=observacoes,
    )

    sessao.add(
        versao
    )

    sessao.flush()

    return versao


def obter_versao_vigente(
    sessao: Session,
    documento_id: str,
) -> VersaoDocumento | None:
    obter_documento(
        sessao,
        documento_id,
    )

    return sessao.scalar(
        select(
            VersaoDocumento
        ).where(
            VersaoDocumento.documento_id
            == documento_id,
            VersaoDocumento.status
            == "vigente",
        )
    )


def validar_versao_para_publicacao(
    versao: VersaoDocumento,
) -> None:
    """
    Valida o conteúdo documental antes de permitir
    que a versão seja publicada.

    Regras:

    - versão sem texto não pode ser publicada;
    - conteúdo suspeito bloqueia publicação;
    - o rascunho permanece intacto;
    - nenhuma versão vigente anterior é alterada
      enquanto a validação não tiver sido aprovada.
    """
    texto = (
        versao.texto_extraido
        or ""
    )

    if not texto.strip():
        raise ErroGovernanca(
            "A versão não possui conteúdo textual "
            "válido para publicação."
        )

    try:
        vds.exigir_documento_seguro(
            texto
        )

    except (
        vds.ErroValidacaoDocumentalSegura
    ) as erro:
        raise ErroGovernanca(
            (
                "A versão não pode ser publicada "
                "porque contém conteúdo "
                "potencialmente inseguro e precisa "
                "ser revisada."
            )
        ) from erro


def publicar_versao(
    sessao: Session,
    *,
    versao_id: str,
    data_vigencia: date | None = None,
) -> VersaoDocumento:
    """
    Torna uma versão vigente.

    Segurança:

    1. valida o conteúdo da nova versão;
    2. somente se estiver seguro continua;
    3. mantém a versão vigente atual intacta
       caso a validação falhe.

    Governança:

    Se já houver outra versão vigente:
    1. torna a anterior obsoleta;
    2. persiste essa alteração;
    3. somente depois publica a nova.

    Essa ordem evita violação do índice único
    que permite apenas uma versão vigente
    por documento.
    """
    versao = obter_versao(
        sessao,
        versao_id,
    )

    documento = obter_documento(
        sessao,
        versao.documento_id,
    )

    if not documento.ativo:
        raise ErroGovernanca(
            "Documento inativo não pode ter "
            "versão publicada."
        )

    validar_versao_para_publicacao(
        versao
    )

    vigente_atual = obter_versao_vigente(
        sessao,
        documento.id,
    )

    if (
        vigente_atual is not None
        and vigente_atual.id
        != versao.id
    ):
        vigente_atual.status = (
            "obsoleta"
        )

        # É proposital.
        #
        # Primeiro removemos do banco a condição
        # status='vigente' da versão anterior.
        #
        # Só depois a nova versão poderá receber
        # status='vigente' sem violar o índice único.
        sessao.flush()

    versao.status = "vigente"

    versao.data_vigencia = (
        data_vigencia
        or date.today()
    )

    sessao.flush()

    return versao


def tornar_versao_obsoleta(
    sessao: Session,
    *,
    versao_id: str,
) -> VersaoDocumento:
    versao = obter_versao(
        sessao,
        versao_id,
    )

    versao.status = "obsoleta"

    sessao.flush()

    return versao


def listar_versoes(
    sessao: Session,
    documento_id: str,
) -> tuple[
    VersaoDocumento,
    ...
]:
    obter_documento(
        sessao,
        documento_id,
    )

    resultado = sessao.scalars(
        select(
            VersaoDocumento
        ).where(
            VersaoDocumento.documento_id
            == documento_id
        ).order_by(
            VersaoDocumento.numero
        )
    ).all()

    return tuple(
        resultado
    )