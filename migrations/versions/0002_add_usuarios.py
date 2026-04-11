"""add usuarios table

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-10

Agrega la tabla usuarios con rol ENUM y FK opcional a empresas.
empresa_id es NULL para superadmin (gestiona toda la plataforma).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ENUM as PgEnum
from sqlalchemy.dialects.postgresql import UUID as PgUUID

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_usuario_rol = PgEnum("superadmin", "admin", "operador", name="usuario_rol", create_type=False)


def upgrade() -> None:
    op.execute("CREATE TYPE usuario_rol AS ENUM ('superadmin', 'admin', 'operador')")

    op.create_table(
        "usuarios",
        sa.Column(
            "id", PgUUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        # Nullable: superadmin no pertenece a ninguna empresa
        sa.Column(
            "empresa_id", PgUUID(as_uuid=True),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("email", sa.String(200), nullable=False),
        sa.Column("username", sa.String(100), nullable=False),
        sa.Column("hashed_password", sa.String(300), nullable=False),
        sa.Column("nombre_completo", sa.String(200), nullable=True),
        sa.Column(
            "rol", _usuario_rol,
            nullable=False,
            server_default=sa.text("'operador'"),
        ),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True),
            nullable=False, server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True),
            nullable=False, server_default=sa.text("now()"),
        ),
    )
    op.create_unique_constraint("uq_usuarios_email", "usuarios", ["email"])
    op.create_unique_constraint(
        "uq_usuarios_empresa_username", "usuarios", ["empresa_id", "username"]
    )
    op.create_index("ix_usuarios_empresa_id", "usuarios", ["empresa_id"])
    op.create_index("ix_usuarios_email", "usuarios", ["email"])


def downgrade() -> None:
    op.drop_table("usuarios")
    op.execute("DROP TYPE usuario_rol")
