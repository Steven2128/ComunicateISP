from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_superadmin
from app.schemas.empresa import EmpresaCreate, EmpresaResponse, EmpresaUpdate
from app.services.empresa_service import EmpresaService

router = APIRouter(prefix="/empresas", tags=["Empresas"])


@router.get(
    "/",
    response_model=list[EmpresaResponse],
    summary="Listar todas las empresas",
)
async def listar_empresas(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    _: dict[str, Any] = Depends(require_superadmin),
) -> list[EmpresaResponse]:
    return await EmpresaService(db).listar(skip=skip, limit=limit)  # type: ignore[return-value]


@router.post(
    "/",
    response_model=EmpresaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear empresa",
)
async def crear_empresa(
    body: EmpresaCreate,
    db: AsyncSession = Depends(get_db),
    _: dict[str, Any] = Depends(require_superadmin),
) -> EmpresaResponse:
    return await EmpresaService(db).crear(body)  # type: ignore[return-value]


@router.get(
    "/{empresa_id}",
    response_model=EmpresaResponse,
    summary="Obtener empresa por ID",
)
async def obtener_empresa(
    empresa_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: dict[str, Any] = Depends(require_superadmin),
) -> EmpresaResponse:
    return await EmpresaService(db).obtener(empresa_id)  # type: ignore[return-value]


@router.patch(
    "/{empresa_id}",
    response_model=EmpresaResponse,
    summary="Actualizar empresa",
)
async def actualizar_empresa(
    empresa_id: UUID,
    body: EmpresaUpdate,
    db: AsyncSession = Depends(get_db),
    _: dict[str, Any] = Depends(require_superadmin),
) -> EmpresaResponse:
    return await EmpresaService(db).actualizar(empresa_id, body)  # type: ignore[return-value]


@router.delete(
    "/{empresa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar empresa",
)
async def eliminar_empresa(
    empresa_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: dict[str, Any] = Depends(require_superadmin),
) -> None:
    await EmpresaService(db).eliminar(empresa_id)
