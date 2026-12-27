from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Table,
    Text,
    UniqueConstraint,
    text,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from banco import BaseModelo


def agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def novo_uuid() -> str:
    return str(uuid4())


usuario_areas = Table(
    "usuario_areas",
    BaseModelo.metadata,

    Column(
        "usuario_id",
        String(36),
        ForeignKey(
            "usuarios.id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    ),

    Column(
        "area_id",
        String(36),
        ForeignKey(
            "areas.id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    ),
)


class Empresa(BaseModelo):
    """Cliente/tenant do sistema."""

    __tablename__ = "empresas"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=novo_uuid,
    )

    nome: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )

    slug: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        unique=True,
        index=True,
    )

    ativa: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    areas: Mapped[list["Area"]] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    documentos: Mapped[list["Documento"]] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    usuarios: Mapped[list["Usuario"]] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    auditorias: Mapped[list["RegistroAuditoria"]] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    registros_utilizacao_ia: Mapped[
        list["RegistroUtilizacaoIA"]
    ] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    configuracao: Mapped["ConfiguracaoEmpresa | None"] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
        uselist=False,
    )

    logotipo: Mapped["LogotipoEmpresa | None"] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
        uselist=False,
    )

    def __repr__(self) -> str:
        return (
            "Empresa("
            f"id={self.id!r}, "
            f"slug={self.slug!r}, "
            f"ativa={self.ativa!r}"
            ")"
        )


class Area(BaseModelo):
    """Área/departamento de uma empresa."""

    __tablename__ = "areas"

    __table_args__ = (
        UniqueConstraint(
            "empresa_id",
            "nome",
            name="uq_areas_empresa_nome",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=novo_uuid,
    )

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    nome: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )

    descricao: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    ativa: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    empresa: Mapped["Empresa"] = relationship(
        back_populates="areas",
    )

    documentos: Mapped[list["Documento"]] = relationship(
        back_populates="area",
    )

    usuarios: Mapped[list["Usuario"]] = relationship(
        secondary=usuario_areas,
        back_populates="areas",
    )

    def __repr__(self) -> str:
        return (
            "Area("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"nome={self.nome!r}"
            ")"
        )


class Usuario(BaseModelo):
    """
    Usuário corporativo.

    Perfis:
    - administrador
    - gestor
    - colaborador
    """

    __tablename__ = "usuarios"

    __table_args__ = (
        UniqueConstraint(
            "empresa_id",
            "email",
            name="uq_usuario_empresa_email",
        ),

        CheckConstraint(
            (
                "perfil IN "
                "('administrador', 'gestor', 'colaborador')"
            ),
            name="ck_usuario_perfil",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=novo_uuid,
    )

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    nome: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
        index=True,
    )

    perfil: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="colaborador",
        index=True,
    )

    ativo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    empresa: Mapped["Empresa"] = relationship(
        back_populates="usuarios",
    )

    areas: Mapped[list["Area"]] = relationship(
        secondary=usuario_areas,
        back_populates="usuarios",
    )

    auditorias: Mapped[list["RegistroAuditoria"]] = relationship(
        back_populates="usuario",
    )

    registros_utilizacao_ia: Mapped[
        list["RegistroUtilizacaoIA"]
    ] = relationship(
        back_populates="usuario",
    )

    def __repr__(self) -> str:
        return (
            "Usuario("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"email={self.email!r}, "
            f"perfil={self.perfil!r}"
            ")"
        )


class Documento(BaseModelo):
    """Documento lógico controlado."""

    __tablename__ = "documentos_corporativos"

    __table_args__ = (
        UniqueConstraint(
            "empresa_id",
            "codigo",
            name="uq_documentos_empresa_codigo",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=novo_uuid,
    )

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    area_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "areas.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    codigo: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    titulo: Mapped[str] = mapped_column(
        String(240),
        nullable=False,
    )

    descricao: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    tipo: Mapped[str | None] = mapped_column(
        String(80),
        nullable=True,
    )

    ativo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    empresa: Mapped["Empresa"] = relationship(
        back_populates="documentos",
    )

    area: Mapped["Area | None"] = relationship(
        back_populates="documentos",
    )

    versoes: Mapped[list["VersaoDocumento"]] = relationship(
        back_populates="documento",
        cascade="all, delete-orphan",
        order_by="VersaoDocumento.numero",
    )

    def __repr__(self) -> str:
        return (
            "Documento("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"codigo={self.codigo!r}"
            ")"
        )


class VersaoDocumento(BaseModelo):
    """
    Versão controlada de documento.

    Estados:
    - rascunho
    - vigente
    - obsoleta
    """

    __tablename__ = "versoes_documento"

    __table_args__ = (
        UniqueConstraint(
            "documento_id",
            "numero",
            name="uq_versoes_documento_numero",
        ),

        CheckConstraint(
            (
                "status IN "
                "('rascunho', 'vigente', 'obsoleta')"
            ),
            name="ck_versao_documento_status",
        ),

        Index(
            "uq_versao_vigente_por_documento",
            "documento_id",
            unique=True,
            postgresql_where=text(
                "status = 'vigente'"
            ),
            sqlite_where=text(
                "status = 'vigente'"
            ),
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=novo_uuid,
    )

    documento_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "documentos_corporativos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    numero: Mapped[int] = mapped_column(
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="rascunho",
        index=True,
    )

    nome_arquivo: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    texto_extraido: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    data_vigencia: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    data_revisao_prevista: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    responsavel: Mapped[str | None] = mapped_column(
        String(160),
        nullable=True,
    )

    aprovador: Mapped[str | None] = mapped_column(
        String(160),
        nullable=True,
    )

    observacoes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    documento: Mapped["Documento"] = relationship(
        back_populates="versoes",
    )

    def __repr__(self) -> str:
        return (
            "VersaoDocumento("
            f"id={self.id!r}, "
            f"documento_id={self.documento_id!r}, "
            f"numero={self.numero!r}, "
            f"status={self.status!r}"
            ")"
        )


class RegistroAuditoria(BaseModelo):
    """
    Registro de atividade corporativa.

    Eventos atuais:
    - login
    - logout
    - consulta
    - consulta_sem_evidencia
    - erro_consulta

    O objetivo é permitir rastreabilidade sem
    armazenar senha, token OIDC ou chave da IA.
    """

    __tablename__ = "registros_auditoria"

    __table_args__ = (
        CheckConstraint(
            (
                "evento IN "
                "('login', 'logout', 'consulta', "
                "'consulta_sem_evidencia', 'erro_consulta', "
                "'configuracao_alterada', 'automacao_executada')"
            ),
            name="ck_auditoria_evento",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=novo_uuid,
    )

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    usuario_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "usuarios.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    evento: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        index=True,
    )

    pergunta: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    modo_busca: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    status_resposta: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    consultou_ia: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    detalhes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        index=True,
    )

    empresa: Mapped["Empresa"] = relationship(
        back_populates="auditorias",
    )

    usuario: Mapped["Usuario | None"] = relationship(
        back_populates="auditorias",
    )

    def __repr__(self) -> str:
        return (
            "RegistroAuditoria("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"usuario_id={self.usuario_id!r}, "
            f"evento={self.evento!r}"
            ")"
        )


class RegistroUtilizacaoIA(BaseModelo):
    """
    Registro operacional de uma chamada ao provedor de IA.

    Permite monitorar:
    - empresa responsável;
    - usuário responsável;
    - provedor e modelo;
    - sucesso ou falha;
    - consumo de tokens;
    - duração da chamada;
    - tipo e código do erro.

    Não armazena perguntas, documentos, respostas,
    credenciais ou mensagens brutas de erro.

    Valores nulos de tokens representam consumo
    desconhecido, não necessariamente consumo zero.

    O sucesso da chamada ao SDK não significa que
    a resposta foi aprovada pela validação documental.
    """

    __tablename__ = "registros_utilizacao_ia"

    __table_args__ = (

        CheckConstraint(
            "tokens_entrada IS NULL OR tokens_entrada >= 0",
            name="ck_utilizacao_ia_tokens_entrada",
        ),

        CheckConstraint(
            "tokens_saida IS NULL OR tokens_saida >= 0",
            name="ck_utilizacao_ia_tokens_saida",
        ),

        CheckConstraint(
            "tokens_total IS NULL OR tokens_total >= 0",
            name="ck_utilizacao_ia_tokens_total",
        ),

        CheckConstraint(
            "tokens_pensamento IS NULL OR tokens_pensamento >= 0",
            name="ck_utilizacao_ia_tokens_pensamento",
        ),

        CheckConstraint(
            "tokens_cache IS NULL OR tokens_cache >= 0",
            name="ck_utilizacao_ia_tokens_cache",
        ),

        CheckConstraint(
            "duracao_ms >= 0",
            name="ck_utilizacao_ia_duracao",
        ),

        CheckConstraint(
            (
                "codigo_erro IS NULL OR "
                "(codigo_erro >= 100 AND codigo_erro <= 599)"
            ),
            name="ck_utilizacao_ia_codigo_erro",
        ),

        CheckConstraint(
            (
                "(sucesso = true AND "
                "tipo_erro IS NULL AND codigo_erro IS NULL) "
                "OR "
                "(sucesso = false AND tipo_erro IS NOT NULL)"
            ),
            name="ck_utilizacao_ia_resultado",
        ),

        CheckConstraint(
            "length(trim(provedor)) > 0",
            name="ck_utilizacao_ia_provedor",
        ),

        CheckConstraint(
            "length(trim(modelo)) > 0",
            name="ck_utilizacao_ia_modelo",
        ),

        Index(
            "ix_utilizacao_ia_empresa_periodo",
            "empresa_id",
            "criado_em_utc",
        ),

        Index(
            "ix_utilizacao_ia_usuario_periodo",
            "empresa_id",
            "usuario_id",
            "criado_em_utc",
        ),

        Index(
            "ix_utilizacao_ia_modelo_periodo",
            "empresa_id",
            "provedor",
            "modelo",
            "criado_em_utc",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=novo_uuid,
    )

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    usuario_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "usuarios.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    provedor: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="gemini",
    )

    modelo: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )

    sucesso: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    tokens_entrada: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    tokens_saida: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    tokens_total: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    tokens_pensamento: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    tokens_cache: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    duracao_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    tipo_erro: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
    )

    codigo_erro: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        index=True,
    )

    empresa: Mapped["Empresa"] = relationship(
        back_populates="registros_utilizacao_ia",
    )

    usuario: Mapped["Usuario | None"] = relationship(
        back_populates="registros_utilizacao_ia",
    )

    @property
    def possui_metadados(self) -> bool:
        return any(
            valor is not None
            for valor in (
                self.tokens_entrada,
                self.tokens_saida,
                self.tokens_total,
                self.tokens_pensamento,
                self.tokens_cache,
            )
        )

    @property
    def duracao_segundos(self) -> float:
        return round(
            self.duracao_ms / 1000,
            3,
        )

    def __repr__(self) -> str:
        return (
            "RegistroUtilizacaoIA("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"usuario_id={self.usuario_id!r}, "
            f"provedor={self.provedor!r}, "
            f"modelo={self.modelo!r}, "
            f"sucesso={self.sucesso!r}"
            ")"
        )

class ConfiguracaoEmpresa(BaseModelo):
    """
    Identidade visual de uma empresa (uma linha por empresa).

    A validação completa fica em configuracoes_corporativas;
    aqui ficam só as garantias portáveis entre SQLite e PostgreSQL.
    """

    __tablename__ = "configuracoes_empresas"

    __table_args__ = (
        CheckConstraint(
            "length(cor_primaria) = 7",
            name="ck_configuracao_cor_primaria",
        ),
        CheckConstraint(
            "length(cor_secundaria) = 7",
            name="ck_configuracao_cor_secundaria",
        ),
        CheckConstraint(
            "length(cor_destaque) = 7",
            name="ck_configuracao_cor_destaque",
        ),
    )

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )

    nome_comercial: Mapped[str] = mapped_column(String(160), nullable=False)
    nome_assistente: Mapped[str] = mapped_column(String(80), nullable=False)
    cor_primaria: Mapped[str] = mapped_column(String(7), nullable=False)
    cor_secundaria: Mapped[str] = mapped_column(String(7), nullable=False)
    cor_destaque: Mapped[str] = mapped_column(String(7), nullable=False)
    mensagem_boas_vindas: Mapped[str] = mapped_column(String(500), nullable=False)
    descricao: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    fontes_expandidas: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    historico_expandido: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    empresa: Mapped["Empresa"] = relationship(
        back_populates="configuracao",
    )

    def __repr__(self) -> str:
        return (
            "ConfiguracaoEmpresa("
            f"empresa_id={self.empresa_id!r}"
            ")"
        )


class LogotipoEmpresa(BaseModelo):
    """
    Logotipo de uma empresa, já reprocessado como PNG.

    Fica separado de configuracoes_empresas para que a leitura
    da configuração não carregue a imagem.
    """

    __tablename__ = "logotipos_empresas"

    __table_args__ = (
        CheckConstraint(
            "largura > 0 AND altura > 0",
            name="ck_logotipo_dimensoes",
        ),
        CheckConstraint(
            "length(sha256) = 64",
            name="ck_logotipo_sha256",
        ),
    )

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )

    conteudo_png: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    largura: Mapped[int] = mapped_column(Integer, nullable=False)
    altura: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    empresa: Mapped["Empresa"] = relationship(
        back_populates="logotipo",
    )

    def __repr__(self) -> str:
        return (
            "LogotipoEmpresa("
            f"empresa_id={self.empresa_id!r}, "
            f"sha256={self.sha256!r}"
            ")"
        )


class TokenAutomacao(BaseModelo):
    """
    Credencial de uma automação externa (n8n) para uma única empresa.

    Guarda só o SHA-256 do token; o valor em claro aparece uma vez,
    na emissão. A empresa da chamada vem daqui, nunca do pedido.
    """

    __tablename__ = "tokens_automacao"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=novo_uuid)

    empresa_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(
            "empresas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    nome: Mapped[str] = mapped_column(String(80), nullable=False)
    hash_sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    escopos: Mapped[str] = mapped_column(String(200), nullable=False)

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=agora_utc,
    )

    expira_em_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revogado_em_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ultimo_uso_em_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    empresa: Mapped["Empresa"] = relationship()

    def __repr__(self) -> str:
        return (
            "TokenAutomacao("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"nome={self.nome!r}"
            ")"
        )
