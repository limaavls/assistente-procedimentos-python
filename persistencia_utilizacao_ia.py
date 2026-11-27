from math import isfinite

from sqlalchemy import select
from sqlalchemy.orm import Session

from modelos import (
    Empresa,
    Usuario,
    RegistroUtilizacaoIA,
)

from monitoramento_ia import (
    ConsumoTokens,
    RegistroChamadaIA,
)

from periodos_metricas import (
    PeriodoMetricas,
    criar_filtro_sql,
)


class ErroPersistenciaUtilizacaoIA(ValueError):
    """Erro controlado da persistência de utilização da IA."""


LIMITE_PADRAO_REGISTROS = 100

LIMITE_MAXIMO_REGISTROS = 1000

MAX_BIGINT = 9223372036854775807


def validar_identificador(
    valor: str,
    campo: str,
) -> str:
    """Valida identificadores corporativos."""

    if (
        not isinstance(valor, str)
        or not valor.strip()
        or len(valor.strip()) > 36
    ):
        raise ErroPersistenciaUtilizacaoIA(
            f"O identificador de {campo} é inválido."
        )

    return valor.strip()


def validar_empresa(
    sessao: Session,
    empresa_id: str,
) -> Empresa:

    empresa_id = validar_identificador(
        empresa_id,
        "empresa",
    )

    empresa = sessao.get(
        Empresa,
        empresa_id,
    )

    if empresa is None:
        raise ErroPersistenciaUtilizacaoIA(
            "Empresa não encontrada."
        )

    return empresa


def validar_usuario(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None,
) -> Usuario | None:
    """
    Confirma que o usuário pertence à empresa.

    Permite registros sem usuário identificado,
    desde que vinculados a uma empresa existente.
    """

    if usuario_id is None:
        return None

    usuario_id = validar_identificador(
        usuario_id,
        "usuário",
    )

    consulta = select(
        Usuario
    ).where(
        Usuario.id == usuario_id,
        Usuario.empresa_id == empresa_id,
    )

    usuario = sessao.scalars(
        consulta
    ).one_or_none()

    if usuario is None:
        raise ErroPersistenciaUtilizacaoIA(
            "Usuário não encontrado na empresa informada."
        )

    return usuario


def validar_texto(
    valor: str,
    *,
    campo: str,
    limite: int,
) -> str:

    if not isinstance(valor, str):
        raise ErroPersistenciaUtilizacaoIA(
            f"O campo {campo} é inválido."
        )

    valor = valor.strip()

    if not valor or len(valor) > limite:
        raise ErroPersistenciaUtilizacaoIA(
            f"O campo {campo} é inválido."
        )

    return valor


def validar_tokens(
    valor: int | None,
    campo: str,
) -> int | None:
    """
    Preserva valores desconhecidos como None.

    Rejeita valores incompatíveis com o tipo
    BigInteger do banco de dados.
    """

    if valor is None:
        return None

    if (
        isinstance(valor, bool)
        or not isinstance(valor, int)
        or valor < 0
        or valor > MAX_BIGINT
    ):
        raise ErroPersistenciaUtilizacaoIA(
            f"Quantidade inválida de {campo}."
        )

    return valor


def validar_consumo(
    consumo: ConsumoTokens,
) -> None:

    if not isinstance(
        consumo,
        ConsumoTokens,
    ):
        raise ErroPersistenciaUtilizacaoIA(
            "Metadados de consumo inválidos."
        )

    campos = (
        "tokens_entrada",
        "tokens_saida",
        "tokens_total",
        "tokens_pensamento",
        "tokens_cache",
    )

    for campo in campos:

        validar_tokens(
            getattr(consumo, campo),
            campo,
        )


def validar_duracao(
    duracao: float,
) -> float:

    if (
        isinstance(duracao, bool)
        or not isinstance(duracao, (int, float))
    ):
        raise ErroPersistenciaUtilizacaoIA(
            "Duração da chamada inválida."
        )

    try:
        duracao = float(duracao)

    except (ValueError, OverflowError):
        raise ErroPersistenciaUtilizacaoIA(
            "Duração da chamada inválida."
        ) from None

    if (
        not isfinite(duracao)
        or duracao < 0
    ):
        raise ErroPersistenciaUtilizacaoIA(
            "Duração da chamada inválida."
        )

    return round(
        duracao,
        3,
    )


def validar_codigo_erro(
    codigo: int | None,
) -> int | None:

    if codigo is None:
        return None

    if (
        isinstance(codigo, bool)
        or not isinstance(codigo, int)
        or not 100 <= codigo <= 599
    ):
        raise ErroPersistenciaUtilizacaoIA(
            "Código de erro HTTP inválido."
        )

    return codigo


def validar_registro_chamada(
    chamada: RegistroChamadaIA,
) -> None:

    if not isinstance(
        chamada,
        RegistroChamadaIA,
    ):
        raise ErroPersistenciaUtilizacaoIA(
            "Registro de chamada à IA inválido."
        )

    validar_texto(
        chamada.provedor,
        campo="provedor",
        limite=40,
    )

    validar_texto(
        chamada.modelo,
        campo="modelo",
        limite=160,
    )

    if not isinstance(
        chamada.sucesso,
        bool,
    ):
        raise ErroPersistenciaUtilizacaoIA(
            "Resultado da chamada inválido."
        )

    validar_duracao(
        chamada.duracao_ms
    )

    validar_consumo(
        chamada.consumo
    )

    validar_codigo_erro(
        chamada.codigo_erro
    )

    if chamada.sucesso:

        if (
            chamada.tipo_erro is not None
            or chamada.codigo_erro is not None
        ):
            raise ErroPersistenciaUtilizacaoIA(
                "Uma chamada bem-sucedida não pode "
                "possuir informações de erro."
            )

    else:

        validar_texto(
            chamada.tipo_erro,
            campo="tipo de erro",
            limite=120,
        )


def registrar_utilizacao_ia(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None,
    chamada: RegistroChamadaIA,
) -> RegistroUtilizacaoIA:
    """
    Persiste uma chamada ao provedor de IA.

    Valida a existência da empresa e a associação
    do usuário antes de gravar os dados.

    Não executa commit diretamente. A transação
    permanece sob responsabilidade do chamador.

    A identidade e a autorização do usuário devem
    ser verificadas antes da chamada desta função.
    """

    validar_registro_chamada(
        chamada
    )

    empresa = validar_empresa(
        sessao,
        empresa_id,
    )

    usuario = validar_usuario(
        sessao,
        empresa_id=empresa.id,
        usuario_id=usuario_id,
    )

    consumo = chamada.consumo

    registro = RegistroUtilizacaoIA(

        empresa_id=empresa.id,

        usuario_id=(
            usuario.id
            if usuario is not None
            else None
        ),

        provedor=chamada.provedor.strip(),

        modelo=chamada.modelo.strip(),

        sucesso=chamada.sucesso,

        tokens_entrada=(
            consumo.tokens_entrada
        ),

        tokens_saida=(
            consumo.tokens_saida
        ),

        tokens_total=(
            consumo.tokens_total
        ),

        tokens_pensamento=(
            consumo.tokens_pensamento
        ),

        tokens_cache=(
            consumo.tokens_cache
        ),

        duracao_ms=validar_duracao(
            chamada.duracao_ms
        ),

        tipo_erro=(
            chamada.tipo_erro.strip()
            if chamada.tipo_erro is not None
            else None
        ),

        codigo_erro=(
            chamada.codigo_erro
        ),
    )

    sessao.add(
        registro
    )

    sessao.flush()

    return registro


def validar_limite(
    limite: int,
) -> int:

    if (
        isinstance(limite, bool)
        or not isinstance(limite, int)
        or limite < 1
    ):
        raise ErroPersistenciaUtilizacaoIA(
            "Limite de registros inválido."
        )

    return min(
        limite,
        LIMITE_MAXIMO_REGISTROS,
    )


def listar_utilizacao_empresa(
    sessao: Session,
    *,
    empresa_id: str,
    usuario_id: str | None = None,
    periodo: PeriodoMetricas | None = None,
    provedor: str | None = None,
    modelo: str | None = None,
    sucesso: bool | None = None,
    limite: int = LIMITE_PADRAO_REGISTROS,
) -> tuple[RegistroUtilizacaoIA, ...]:
    """
    Lista registros de utilização de uma empresa.

    Permite filtros por usuário, período,
    provedor, modelo e resultado da chamada.

    Não substitui a autorização administrativa.
    """

    empresa = validar_empresa(
        sessao,
        empresa_id,
    )

    limite = validar_limite(
        limite
    )

    registro = RegistroUtilizacaoIA

    consulta = select(
        registro
    ).where(
        registro.empresa_id == empresa.id
    )

    if usuario_id is not None:

        usuario = validar_usuario(
            sessao,
            empresa_id=empresa.id,
            usuario_id=usuario_id,
        )

        consulta = consulta.where(
            registro.usuario_id == usuario.id
        )

    if periodo is not None:

        if not isinstance(
            periodo,
            PeriodoMetricas,
        ):
            raise ErroPersistenciaUtilizacaoIA(
                "Período de utilização inválido."
            )

        consulta = consulta.where(
            criar_filtro_sql(
                registro.criado_em_utc,
                periodo,
            )
        )

    if provedor is not None:

        provedor = validar_texto(
            provedor,
            campo="provedor",
            limite=40,
        )

        consulta = consulta.where(
            registro.provedor == provedor
        )

    if modelo is not None:

        modelo = validar_texto(
            modelo,
            campo="modelo",
            limite=160,
        )

        consulta = consulta.where(
            registro.modelo == modelo
        )

    if sucesso is not None:

        if not isinstance(
            sucesso,
            bool,
        ):
            raise ErroPersistenciaUtilizacaoIA(
                "Filtro de resultado inválido."
            )

        consulta = consulta.where(
            registro.sucesso.is_(sucesso)
        )

    consulta = consulta.order_by(
        registro.criado_em_utc.desc(),
        registro.id.desc(),
    ).limit(
        limite
    )

    return tuple(
        sessao.scalars(
            consulta
        ).all()
    )


def obter_registro_utilizacao(
    sessao: Session,
    *,
    empresa_id: str,
    registro_id: str,
) -> RegistroUtilizacaoIA | None:
    """
    Recupera um registro individual.

    O identificador do registro sozinho
    não permite acessar dados de outra empresa.
    """

    empresa = validar_empresa(
        sessao,
        empresa_id,
    )

    registro_id = validar_identificador(
        registro_id,
        "registro",
    )

    consulta = select(
        RegistroUtilizacaoIA
    ).where(
        RegistroUtilizacaoIA.id == registro_id,
        RegistroUtilizacaoIA.empresa_id == empresa.id,
    )

    return sessao.scalars(
        consulta
    ).one_or_none()


def utilizacao_para_dicionario(
    registro: RegistroUtilizacaoIA,
) -> dict:
    """
    Converte o registro em dados adequados
    para o futuro painel administrativo.
    """

    return {
        "id": registro.id,

        "empresa_id": registro.empresa_id,

        "usuario_id": registro.usuario_id,

        "provedor": registro.provedor,

        "modelo": registro.modelo,

        "sucesso": registro.sucesso,

        "tokens_entrada": (
            registro.tokens_entrada
        ),

        "tokens_saida": (
            registro.tokens_saida
        ),

        "tokens_total": (
            registro.tokens_total
        ),

        "tokens_pensamento": (
            registro.tokens_pensamento
        ),

        "tokens_cache": (
            registro.tokens_cache
        ),

        "possui_metadados": (
            registro.possui_metadados
        ),

        "duracao_ms": (
            registro.duracao_ms
        ),

        "duracao_segundos": (
            registro.duracao_segundos
        ),

        "tipo_erro": registro.tipo_erro,

        "codigo_erro": registro.codigo_erro,

        "criado_em_utc": (
            registro.criado_em_utc.isoformat()
            if registro.criado_em_utc is not None
            else None
        ),
    }


def utilizacoes_para_tabela(
    registros: tuple[RegistroUtilizacaoIA, ...],
) -> list[dict]:

    return [
        utilizacao_para_dicionario(registro)
        for registro in registros
    ]