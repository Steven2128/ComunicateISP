"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-04-10

Crea los ENUMs nativos de PostgreSQL y las cuatro tablas core del sistema:
  empresas → nodos → olt_configs → onus_provisionadas

Todos los modelos tenant-scoped incluyen empresa_id con FK e índices compuestos
para garantizar rendimiento constante por tenant sin importar el tamaño total de la tabla.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ENUM as PgEnum
from sqlalchemy.dialects.postgresql import INET, MACADDR
from sqlalchemy.dialects.postgresql import UUID as PgUUID

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Tipos ENUM – create_type=False porque se crean explícitamente antes de las tablas
_olt_marca = PgEnum("huawei", "zte", "fiberhome", "cdata", name="olt_marca", create_type=False)
_onu_estado = PgEnum(
    "descubierta", "autorizada", "desautorizada", "falla", "offline",
    name="onu_estado",
    create_type=False,
)
_nodo_tipo = PgEnum("mikrotik", "olt", "mixto", name="nodo_tipo", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()

    # ── 1. Crear tipos ENUM nativos ───────────────────────────────────────────
    op.execute("CREATE TYPE olt_marca  AS ENUM ('huawei', 'zte', 'fiberhome', 'cdata')")
    op.execute("CREATE TYPE onu_estado AS ENUM ('descubierta', 'autorizada', 'desautorizada', 'falla', 'offline')")
    op.execute("CREATE TYPE nodo_tipo  AS ENUM ('mikrotik', 'olt', 'mixto')")

    # ── 2. Tabla: empresas ────────────────────────────────────────────────────
    op.create_table(
        "empresas",
        sa.Column(
            "id", PgUUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("nombre", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("nit", sa.String(30), nullable=True),
        sa.Column("activa", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("max_clientes", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_unique_constraint("uq_empresas_slug", "empresas", ["slug"])
    op.create_index("ix_empresas_slug", "empresas", ["slug"])
    op.create_index(
        "ix_empresas_activa", "empresas", ["activa"],
        postgresql_where=sa.text("activa = true"),
    )

    # ── 3. Tabla: nodos ───────────────────────────────────────────────────────
    op.create_table(
        "nodos",
        sa.Column(
            "id", PgUUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "empresa_id", PgUUID(as_uuid=True),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("nombre", sa.String(200), nullable=False),
        sa.Column("tipo", _nodo_tipo, nullable=False),
        sa.Column("ip_gestion", INET(), nullable=False),
        sa.Column("ubicacion", sa.String(500), nullable=True),
        sa.Column("latitud", sa.Double(), nullable=True),
        sa.Column("longitud", sa.Double(), nullable=True),
        sa.Column("mk_usuario", sa.String(100), nullable=True),
        sa.Column("mk_password", sa.String(300), nullable=True),
        sa.Column("mk_puerto_api", sa.Integer(), nullable=False, server_default=sa.text("443")),
        sa.Column("mk_use_ssl", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
    op.create_index("ix_nodos_empresa_id", "nodos", ["empresa_id"])
    op.create_unique_constraint("uq_nodos_empresa_nombre", "nodos", ["empresa_id", "nombre"])
    op.create_index("ix_nodos_empresa_tipo", "nodos", ["empresa_id", "tipo"])
    op.create_index(
        "ix_nodos_empresa_activo", "nodos", ["empresa_id", "activo"],
        postgresql_where=sa.text("activo = true"),
    )

    # ── 4. Tabla: olt_configs ─────────────────────────────────────────────────
    op.create_table(
        "olt_configs",
        sa.Column(
            "id", PgUUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "empresa_id", PgUUID(as_uuid=True),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "nodo_id", PgUUID(as_uuid=True),
            sa.ForeignKey("nodos.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("marca", _olt_marca, nullable=False),
        sa.Column("modelo", sa.String(100), nullable=True),
        sa.Column("ip_gestion", INET(), nullable=False),
        sa.Column("puerto", sa.Integer(), nullable=False, server_default=sa.text("23")),
        sa.Column(
            "protocolo", sa.String(10),
            nullable=False, server_default=sa.text("'ssh'"),
        ),
        sa.Column("usuario", sa.String(100), nullable=False),
        sa.Column("password", sa.String(300), nullable=False),
        sa.Column("enable_password", sa.String(300), nullable=True),
        sa.Column("total_pons", sa.SmallInteger(), nullable=False, server_default=sa.text("8")),
        sa.Column("snmp_community", sa.String(100), nullable=True),
        sa.Column(
            "snmp_version", sa.String(4),
            nullable=True, server_default=sa.text("'2c'"),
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
    op.create_index("ix_olt_configs_empresa_id", "olt_configs", ["empresa_id"])
    op.create_index("ix_olt_configs_nodo_id", "olt_configs", ["nodo_id"])
    op.create_unique_constraint(
        "uq_olt_configs_empresa_ip", "olt_configs", ["empresa_id", "ip_gestion"]
    )
    op.create_index("ix_olt_configs_empresa_marca", "olt_configs", ["empresa_id", "marca"])

    # ── 5. Tabla: onus_provisionadas ──────────────────────────────────────────
    op.create_table(
        "onus_provisionadas",
        sa.Column(
            "id", PgUUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "empresa_id", PgUUID(as_uuid=True),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "olt_config_id", PgUUID(as_uuid=True),
            sa.ForeignKey("olt_configs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        # Ubicación física
        sa.Column("frame", sa.SmallInteger(), nullable=False, server_default=sa.text("0")),
        sa.Column("slot", sa.SmallInteger(), nullable=False),
        sa.Column("pon_port", sa.SmallInteger(), nullable=False),
        sa.Column("onu_id", sa.SmallInteger(), nullable=True),
        # Identificación
        sa.Column("serial_number", sa.String(20), nullable=False),
        sa.Column("mac_address", MACADDR(), nullable=True),
        sa.Column("modelo_onu", sa.String(100), nullable=True),
        # Aprovisionamiento
        sa.Column(
            "estado", _onu_estado,
            nullable=False, server_default=sa.text("'descubierta'"),
        ),
        sa.Column("perfil_linea", sa.String(100), nullable=True),
        sa.Column("perfil_servicio", sa.String(100), nullable=True),
        sa.Column("vlan_id", sa.Integer(), nullable=True),
        sa.Column("descripcion", sa.String(500), nullable=True),
        # Métricas ópticas
        sa.Column("rx_power_dbm", sa.Float(), nullable=True),
        sa.Column("tx_power_dbm", sa.Float(), nullable=True),
        sa.Column("temperatura_c", sa.Float(), nullable=True),
        sa.Column("distancia_km", sa.Float(), nullable=True),
        sa.Column("ultima_lectura", sa.TIMESTAMP(timezone=True), nullable=True),
        # Auditoría
        sa.Column("autorizado_por", sa.String(200), nullable=True),
        sa.Column("autorizado_en", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("desautorizado_en", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.TIMESTAMP(timezone=True),
            nullable=False, server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at", sa.TIMESTAMP(timezone=True),
            nullable=False, server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_onus_empresa_id", "onus_provisionadas", ["empresa_id"])
    op.create_index("ix_onus_olt_config_id", "onus_provisionadas", ["olt_config_id"])
    op.create_unique_constraint(
        "uq_onus_empresa_serial", "onus_provisionadas", ["empresa_id", "serial_number"]
    )
    op.create_index("ix_onus_empresa_estado", "onus_provisionadas", ["empresa_id", "estado"])
    op.create_index(
        "ix_onus_olt_pon", "onus_provisionadas",
        ["olt_config_id", "frame", "slot", "pon_port"],
    )
    op.create_index("ix_onus_empresa_olt", "onus_provisionadas", ["empresa_id", "olt_config_id"])


def downgrade() -> None:
    op.drop_table("onus_provisionadas")
    op.drop_table("olt_configs")
    op.drop_table("nodos")
    op.drop_table("empresas")

    op.execute("DROP TYPE onu_estado")
    op.execute("DROP TYPE olt_marca")
    op.execute("DROP TYPE nodo_tipo")
