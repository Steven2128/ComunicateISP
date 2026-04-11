import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TenantMixin, NodoTipo, nodo_tipo_enum


class Nodo(TenantMixin, Base):
    """
    Punto de presencia de red (POP).
    Puede ser un router MikroTik, una OLT, o ambos en el mismo sitio.
    Las credenciales MikroTik (mk_*) solo aplican cuando tipo IN (mikrotik, mixto).
    mk_password se almacena cifrado con Fernet — usar security.decrypt_field() para leer.
    """

    __tablename__ = "nodos"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=sa.text("gen_random_uuid()"),
    )
    nombre: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    tipo: Mapped[NodoTipo] = mapped_column(nodo_tipo_enum, nullable=False)
    ip_gestion: Mapped[str] = mapped_column(INET, nullable=False)
    ubicacion: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    latitud: Mapped[float | None] = mapped_column(sa.Double(), nullable=True)
    longitud: Mapped[float | None] = mapped_column(sa.Double(), nullable=True)

    # Credenciales MikroTik (cifradas con Fernet)
    mk_usuario: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    mk_password: Mapped[str | None] = mapped_column(sa.String(300), nullable=True)
    mk_puerto_api: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, server_default=sa.text("443")
    )
    mk_use_ssl: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.text("true")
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
        sa.UniqueConstraint("empresa_id", "nombre", name="uq_nodos_empresa_nombre"),
        sa.Index("ix_nodos_empresa_tipo", "empresa_id", "tipo"),
        sa.Index(
            "ix_nodos_empresa_activo",
            "empresa_id",
            "activo",
            postgresql_where=sa.text("activo = true"),
        ),
    )
