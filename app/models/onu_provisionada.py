import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import MACADDR
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TenantMixin, OnuEstado, onu_estado_enum


class ONUProvisionada(TenantMixin, Base):
    """
    Registro de una ONU/ONT — descubierta o aprovisionada.

    Nota de diseño: empresa_id está denormalizado aquí (también derivable
    via olt_config → nodo → empresa) para que todas las queries tenant-scoped
    sobre ONUs usen un índice simple (empresa_id, ...) sin JOINs.
    """

    __tablename__ = "onus_provisionadas"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=sa.text("gen_random_uuid()"),
    )
    olt_config_id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        sa.ForeignKey("olt_configs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ── Ubicación física en la OLT ────────────────────────────────────────────
    frame: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("0")
    )
    slot: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    pon_port: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    # onu_id es NULL para ONUs descubiertas pero aún no autorizadas
    onu_id: Mapped[int | None] = mapped_column(sa.SmallInteger, nullable=True)

    # ── Identificación ────────────────────────────────────────────────────────
    serial_number: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    mac_address: Mapped[str | None] = mapped_column(MACADDR, nullable=True)
    modelo_onu: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)

    # ── Aprovisionamiento ─────────────────────────────────────────────────────
    estado: Mapped[OnuEstado] = mapped_column(
        onu_estado_enum,
        nullable=False,
        server_default=sa.text("'descubierta'"),
    )
    perfil_linea: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    perfil_servicio: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    vlan_id: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    descripcion: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)

    # ── Métricas de señal (última lectura SNMP/CLI) ───────────────────────────
    rx_power_dbm: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    tx_power_dbm: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    temperatura_c: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    distancia_km: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    ultima_lectura: Mapped[datetime | None] = mapped_column(
        sa.TIMESTAMP(timezone=True), nullable=True
    )

    # ── Auditoría ─────────────────────────────────────────────────────────────
    autorizado_por: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    autorizado_en: Mapped[datetime | None] = mapped_column(
        sa.TIMESTAMP(timezone=True), nullable=True
    )
    desautorizado_en: Mapped[datetime | None] = mapped_column(
        sa.TIMESTAMP(timezone=True), nullable=True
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
        sa.UniqueConstraint("empresa_id", "serial_number", name="uq_onus_empresa_serial"),
        sa.Index("ix_onus_empresa_estado", "empresa_id", "estado"),
        sa.Index("ix_onus_olt_pon", "olt_config_id", "frame", "slot", "pon_port"),
        sa.Index("ix_onus_empresa_olt", "empresa_id", "olt_config_id"),
    )
