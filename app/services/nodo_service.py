from typing import cast
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import encrypt_field
from app.models.base import tenant_query
from app.models.nodo import Nodo
from app.schemas.nodo import NodoCreate, NodoUpdate


class NodoService:
    """
    CRUD de nodos filtrado por tenant (empresa_id).
    Construir con (db, empresa_id) — todos los métodos operan
    exclusivamente sobre datos de esa empresa.
    """

    def __init__(self, db: AsyncSession, empresa_id: UUID) -> None:
        self._db = db
        self._eid = empresa_id

    async def listar(self, solo_activos: bool = True) -> list[Nodo]:
        stmt = tenant_query(self._db, Nodo, self._eid)
        if solo_activos:
            stmt = stmt.where(Nodo.activo == True)  # noqa: E712
        stmt = stmt.order_by(Nodo.nombre)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def obtener(self, nodo_id: UUID) -> Nodo:
        stmt = tenant_query(self._db, Nodo, self._eid).where(Nodo.id == nodo_id)
        result = await self._db.execute(stmt)
        nodo = result.scalar_one_or_none()
        if nodo is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nodo no encontrado",
            )
        return cast(Nodo, nodo)

    async def crear(self, data: NodoCreate) -> Nodo:
        dump = data.model_dump()
        # Cifrar la contraseña MikroTik antes de persistir
        if dump.get("mk_password"):
            dump["mk_password"] = encrypt_field(dump["mk_password"])
        nodo = Nodo(**dump, empresa_id=self._eid)
        self._db.add(nodo)
        await self._db.flush()
        await self._db.refresh(nodo)
        return nodo

    async def actualizar(self, nodo_id: UUID, data: NodoUpdate) -> Nodo:
        nodo = await self.obtener(nodo_id)
        changes = data.model_dump(exclude_none=True)
        # Re-cifrar si se cambia la contraseña
        if "mk_password" in changes:
            changes["mk_password"] = encrypt_field(changes["mk_password"])
        for field, value in changes.items():
            setattr(nodo, field, value)
        await self._db.flush()
        await self._db.refresh(nodo)
        return nodo

    async def eliminar(self, nodo_id: UUID) -> None:
        nodo = await self.obtener(nodo_id)
        await self._db.delete(nodo)
        await self._db.flush()
