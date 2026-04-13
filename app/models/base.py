import enum
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, declared_attr, Mapped, mapped_column


# ── Enums Python (espejo de los tipos nativos PostgreSQL) ─────────────────────


class OltMarca(str, enum.Enum):
    HUAWEI = "huawei"
    ZTE = "zte"
    FIBERHOME = "fiberhome"
    CDATA = "cdata"


class OnuEstado(str, enum.Enum):
    DESCUBIERTA = "descubierta"
    AUTORIZADA = "autorizada"
    DESAUTORIZADA = "desautorizada"
    FALLA = "falla"
    OFFLINE = "offline"


class NodoTipo(str, enum.Enum):
    MIKROTIK = "mikrotik"
    OLT = "olt"
    MIXTO = "mixto"


# Tipos SQLAlchemy enlazados a los ENUMs nativos de PostgreSQL
olt_marca_enum = sa.Enum(OltMarca, name="olt_marca", native_enum=True, values_callable=lambda obj: [e.value for e in obj])
onu_estado_enum = sa.Enum(OnuEstado, name="onu_estado", native_enum=True, values_callable=lambda obj: [e.value for e in obj])
nodo_tipo_enum = sa.Enum(NodoTipo, name="nodo_tipo", native_enum=True, values_callable=lambda obj: [e.value for e in obj])


# ── Base declarativa ──────────────────────────────────────────────────────────


class Base(DeclarativeBase):
    pass


# ── Mixin multi-tenant ────────────────────────────────────────────────────────


class TenantMixin:
    """
    Mixin para todos los modelos tenant-scoped.
    Provee la columna empresa_id con FK a 'empresas' e índice simple.
    Los índices compuestos se definen en __table_args__ de cada modelo.
    """

    @declared_attr
    def empresa_id(cls) -> Mapped[UUID]:
        return mapped_column(
            sa.UUID(as_uuid=True),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )


# ── Helper de query multi-tenant ──────────────────────────────────────────────


def tenant_query(session: AsyncSession, model: type, empresa_id: UUID) -> sa.Select:  # type: ignore[type-arg]
    """
    Retorna un SELECT pre-filtrado por empresa_id.

    Todo service method sobre un modelo tenant-scoped DEBE usar esta función
    en lugar de sa.select(Model) directo. Esto garantiza que ninguna query
    pueda acceder a datos de otra empresa por omisión.

    Uso:
        stmt = tenant_query(db, Nodo, empresa_id).where(Nodo.activo == True)
        result = await db.execute(stmt)
        nodos = result.scalars().all()
    """
    return sa.select(model).where(model.empresa_id == empresa_id)  # type: ignore[attr-defined]
