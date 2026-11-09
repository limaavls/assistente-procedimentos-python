from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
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
    return datetime.now(
        timezone.utc
    )


def novo_uuid() -> str:
    return str(
        uuid4()
    )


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
    """
    Cliente/tenant do sistema.
    """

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
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    areas: Mapped[
        list["Area"]
    ] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    documentos: Mapped[
        list["Documento"]
    ] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    usuarios: Mapped[
        list["Usuario"]
    ] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    auditorias: Mapped[
        list["RegistroAuditoria"]
    ] = relationship(
        back_populates="empresa",
        cascade="all, delete-orphan",
    )

    def __repr__(
        self,
    ) -> str:
        return (
            "Empresa("
            f"id={self.id!r}, "
            f"slug={self.slug!r}, "
            f"ativa={self.ativa!r}"
            ")"
        )


class Area(BaseModelo):
    """
    Área/departamento de uma empresa.
    """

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

    descricao: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    ativa: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
    )

    empresa: Mapped[
        "Empresa"
    ] = relationship(
        back_populates="areas",
    )

    documentos: Mapped[
        list["Documento"]
    ] = relationship(
        back_populates="area",
    )

    usuarios: Mapped[
        list["Usuario"]
    ] = relationship(
        secondary=usuario_areas,
        back_populates="areas",
    )

    def __repr__(
        self,
    ) -> str:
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
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    empresa: Mapped[
        "Empresa"
    ] = relationship(
        back_populates="usuarios",
    )

    areas: Mapped[
        list["Area"]
    ] = relationship(
        secondary=usuario_areas,
        back_populates="usuarios",
    )

    auditorias: Mapped[
        list["RegistroAuditoria"]
    ] = relationship(
        back_populates="usuario",
    )

    def __repr__(
        self,
    ) -> str:
        return (
            "Usuario("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"email={self.email!r}, "
            f"perfil={self.perfil!r}"
            ")"
        )


class Documento(BaseModelo):
    """
    Documento lógico controlado.
    """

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

    area_id: Mapped[
        str | None
    ] = mapped_column(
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

    descricao: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    tipo: Mapped[
        str | None
    ] = mapped_column(
        String(80),
        nullable=True,
    )

    ativo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    empresa: Mapped[
        "Empresa"
    ] = relationship(
        back_populates="documentos",
    )

    area: Mapped[
        "Area | None"
    ] = relationship(
        back_populates="documentos",
    )

    versoes: Mapped[
        list["VersaoDocumento"]
    ] = relationship(
        back_populates="documento",
        cascade="all, delete-orphan",
        order_by="VersaoDocumento.numero",
    )

    def __repr__(
        self,
    ) -> str:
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

    nome_arquivo: Mapped[
        str | None
    ] = mapped_column(
        String(255),
        nullable=True,
    )

    texto_extraido: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    data_vigencia: Mapped[
        date | None
    ] = mapped_column(
        Date,
        nullable=True,
    )

    data_revisao_prevista: Mapped[
        date | None
    ] = mapped_column(
        Date,
        nullable=True,
    )

    responsavel: Mapped[
        str | None
    ] = mapped_column(
        String(160),
        nullable=True,
    )

    aprovador: Mapped[
        str | None
    ] = mapped_column(
        String(160),
        nullable=True,
    )

    observacoes: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
    )

    atualizado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
        onupdate=agora_utc,
    )

    documento: Mapped[
        "Documento"
    ] = relationship(
        back_populates="versoes",
    )

    def __repr__(
        self,
    ) -> str:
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
                "'consulta_sem_evidencia', 'erro_consulta')"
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

    usuario_id: Mapped[
        str | None
    ] = mapped_column(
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

    pergunta: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    modo_busca: Mapped[
        str | None
    ] = mapped_column(
        String(30),
        nullable=True,
    )

    status_resposta: Mapped[
        str | None
    ] = mapped_column(
        String(30),
        nullable=True,
    )

    consultou_ia: Mapped[
        bool | None
    ] = mapped_column(
        Boolean,
        nullable=True,
    )

    detalhes: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    criado_em_utc: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        default=agora_utc,
        index=True,
    )

    empresa: Mapped[
        "Empresa"
    ] = relationship(
        back_populates="auditorias",
    )

    usuario: Mapped[
        "Usuario | None"
    ] = relationship(
        back_populates="auditorias",
    )

    def __repr__(
        self,
    ) -> str:
        return (
            "RegistroAuditoria("
            f"id={self.id!r}, "
            f"empresa_id={self.empresa_id!r}, "
            f"usuario_id={self.usuario_id!r}, "
            f"evento={self.evento!r}"
            ")"
        )