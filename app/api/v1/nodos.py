from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_empresa_id
from app.schemas.nodo import NodoCreate, NodoResponse, NodoUpdate
from app.services.nodo_service import NodoService

router = APIRouter(prefix="/nodos", tags=["Nodos"])


@router.get(
    "/",
    response_model=list[NodoResponse],
    summary="Listar nodos de la empresa",
)
async def listar_nodos(
    solo_activos: bool = True,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> list[NodoResponse]:
    return await NodoService(db, empresa_id).listar(solo_activos=solo_activos)  # type: ignore[return-value]


@router.post(
    "/",
    response_model=NodoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear nodo",
)
async def crear_nodo(
    body: NodoCreate,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> NodoResponse:
    return await NodoService(db, empresa_id).crear(body)  # type: ignore[return-value]


@router.get(
    "/{nodo_id}",
    response_model=NodoResponse,
    summary="Obtener nodo por ID",
)
async def obtener_nodo(
    nodo_id: UUID,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> NodoResponse:
    return await NodoService(db, empresa_id).obtener(nodo_id)  # type: ignore[return-value]


@router.patch(
    "/{nodo_id}",
    response_model=NodoResponse,
    summary="Actualizar nodo",
)
async def actualizar_nodo(
    nodo_id: UUID,
    body: NodoUpdate,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> NodoResponse:
    return await NodoService(db, empresa_id).actualizar(nodo_id, body)  # type: ignore[return-value]


@router.delete(
    "/{nodo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar nodo",
)
async def eliminar_nodo(
    nodo_id: UUID,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> None:
    await NodoService(db, empresa_id).eliminar(nodo_id)
