import enum
import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class UsuarioRol(str, enum.Enum):
    SUPERADMIN = "superadmin"
    ADMIN = "admin"
    OPERADOR = "operador"


usuario_rol_enum = sa.Enum(UsuarioRol, name="usuario_rol", native_enum=True)


class Usuario(Base):
    """
    Usuario del sistema. No hereda TenantMixin porque el superadmin
    no pertenece a ninguna empresa (empresa_id nullable).

    Los usuarios normales (admin, operador) siempre tienen empresa_id.
    El superadmin tiene empresa_id = NULL y puede gestionar todas las empresas.
    """

    __tablename__ = "usuarios"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=sa.text("gen_random_uuid()"),
    )
    # Nullable: superadmin no pertenece a ninguna empresa
    empresa_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.UUID(as_uuid=True),
        sa.ForeignKey("empresas.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    email: Mapped[str] = mapped_column(sa.String(200), nullable=False, unique=True)
    username: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    hashed_password: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    nombre_completo: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    rol: Mapped[UsuarioRol] = mapped_column(
        usuario_rol_enum,
        nullable=False,
        server_default=sa.text("'operador'"),
    )
    activo: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.TIMESTAMP(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.TIMESTAMP(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        # username único dentro de la misma empresa
        sa.UniqueConstraint("empresa_id", "username", name="uq_usuarios_empresa_username"),
        sa.Index("ix_usuarios_empresa_id", "empresa_id"),
        sa.Index("ix_usuarios_email", "email"),
    )
