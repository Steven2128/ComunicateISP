from uuid import UUID

import sqlalchemy as sa
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.empresa import Empresa
from app.schemas.empresa import EmpresaCreate, EmpresaUpdate


class EmpresaService:
    """
    CRUD de empresas. Solo accesible para usuarios con rol superadmin.
    No es tenant-scoped (opera sobre todas las empresas de la plataforma).
    La restricción de rol se aplica en la capa de rutas, no aquí.
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def listar(self, skip: int = 0, limit: int = 50) -> list[Empresa]:
        result = await self._db.execute(
            sa.select(Empresa)
            .order_by(Empresa.nombre)
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def obtener(self, empresa_id: UUID) -> Empresa:
        result = await self._db.execute(
            sa.select(Empresa).where(Empresa.id == empresa_id)
        )
        empresa = result.scalar_one_or_none()
        if empresa is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Empresa no encontrada",
            )
        return empresa

    async def crear(self, data: EmpresaCreate) -> Empresa:
        # Verificar que el slug no esté en uso
        existing = await self._db.execute(
            sa.select(Empresa).where(Empresa.slug == data.slug)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El slug '{data.slug}' ya está en uso",
            )
        empresa = Empresa(**data.model_dump())
        self._db.add(empresa)
        await self._db.flush()
        await self._db.refresh(empresa)
        return empresa

    async def actualizar(self, empresa_id: UUID, data: EmpresaUpdate) -> Empresa:
        empresa = await self.obtener(empresa_id)
        changes = data.model_dump(exclude_none=True)

        if "slug" in changes and changes["slug"] != empresa.slug:
            existing = await self._db.execute(
                sa.select(Empresa).where(Empresa.slug == changes["slug"])
            )
            if existing.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"El slug '{changes['slug']}' ya está en uso",
                )

        for field, value in changes.items():
            setattr(empresa, field, value)

        await self._db.flush()
        await self._db.refresh(empresa)
        return empresa

    async def eliminar(self, empresa_id: UUID) -> None:
        empresa = await self.obtener(empresa_id)
        await self._db.delete(empresa)
        await self._db.flush()
