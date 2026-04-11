from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_empresa_id
from app.schemas.mikrotik import (
    DesprovisarClienteRequest,
    ProvisionarClienteRequest,
    ProvisionarClienteResponse,
)
from app.services.mikrotik_service import MikroTikService

router = APIRouter(prefix="/nodos/{nodo_id}/mikrotik", tags=["MikroTik"])


@router.post(
    "/provisionar",
    response_model=ProvisionarClienteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Provisionar suscriptor PPPoE",
    description=(
        "Crea un PPPoE secret y una Simple Queue en el router MikroTik del nodo. "
        "Si la creación de la queue falla, el secret se elimina automáticamente."
    ),
)
async def provisionar_cliente(
    nodo_id: UUID,
    body: ProvisionarClienteRequest,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> ProvisionarClienteResponse:
    return await MikroTikService(db, empresa_id).provisionar_cliente(
        nodo_id=nodo_id,
        username=body.username,
        password=body.password,
        profile=body.profile,
        max_limit=body.max_limit,
        remote_address=body.remote_address,
        comment=body.comment,
    )


@router.delete(
    "/desprovisionar",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Desprovisionar suscriptor PPPoE",
    description=(
        "Elimina el PPPoE secret y la Simple Queue del usuario en el router. "
        "Opera en modo best-effort: si alguno ya no existe, continúa sin error."
    ),
)
async def desprovisionar_cliente(
    nodo_id: UUID,
    body: DesprovisarClienteRequest,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> None:
    await MikroTikService(db, empresa_id).desprovisionar_cliente(
        nodo_id=nodo_id,
        username=body.username,
    )
