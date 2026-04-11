import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Empresa(Base):
    """
    Representa un ISP / tenant del sistema.
    Todos los demás modelos tienen empresa_id apuntando a esta tabla.
    """

    __tablename__ = "empresas"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=sa.text("gen_random_uuid()"),
    )
    nombre: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    slug: Mapped[str] = mapped_column(sa.String(100), nullable=False, unique=True)
    nit: Mapped[str | None] = mapped_column(sa.String(30), nullable=True)
    activa: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.text("true")
    )
    # Límite de clientes por licencia (NULL = sin límite)
    max_clientes: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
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
        sa.Index("ix_empresas_slug", "slug"),
        sa.Index(
            "ix_empresas_activa",
            "activa",
            postgresql_where=sa.text("activa = true"),
        ),
    )
