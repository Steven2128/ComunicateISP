import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TenantMixin, OltMarca, olt_marca_enum


class OLTConfig(TenantMixin, Base):
    """
    Configuración de un chasis OLT.
    Vinculado a un Nodo de tipo 'olt' o 'mixto'.
    Un nodo puede tener múltiples OLTs (ej: varios chasis en el mismo POP).

    Los campos usuario/password/enable_password se almacenan cifrados con Fernet.
    Usar security.decrypt_field() antes de conectarse al equipo.
    """

    __tablename__ = "olt_configs"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=sa.text("gen_random_uuid()"),
    )
    nodo_id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        sa.ForeignKey("nodos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    marca: Mapped[OltMarca] = mapped_column(olt_marca_enum, nullable=False)
    modelo: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    ip_gestion: Mapped[str] = mapped_column(INET, nullable=False)
    puerto: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, server_default=sa.text("23")
    )
    protocolo: Mapped[str] = mapped_column(
        sa.String(10), nullable=False, server_default=sa.text("'ssh'")
    )

    # Credenciales (cifradas con Fernet)
    usuario: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    password: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    enable_password: Mapped[str | None] = mapped_column(sa.String(300), nullable=True)

    total_pons: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("8")
    )
    snmp_community: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    snmp_version: Mapped[str | None] = mapped_column(
        sa.String(4), nullable=True, server_default=sa.text("'2c'")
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
        sa.UniqueConstraint("empresa_id", "ip_gestion", name="uq_olt_configs_empresa_ip"),
        sa.Index("ix_olt_configs_empresa_marca", "empresa_id", "marca"),
    )
