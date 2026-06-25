from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_empresa_id
from app.schemas.olt import (
    AutorizarONURequest,
    OLTConfigCreate,
    OLTConfigResponse,
    OLTConfigUpdate,
    ONUProvisionadaResponse,
)
from app.services.olt_service import OLTService

router = APIRouter(prefix="/olts", tags=["OLTs"])


# ── CRUD OLT Configs ──────────────────────────────────────────────────────────

@router.get("/", response_model=list[OLTConfigResponse], summary="Listar OLTs")
async def listar_olts(
    nodo_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> list[OLTConfigResponse]:
    return await OLTService(db, empresa_id).listar_configs(nodo_id=nodo_id)  # type: ignore[return-value]


@router.post(
    "/",
    response_model=OLTConfigResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar OLT",
)
async def crear_olt(
    body: OLTConfigCreate,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> OLTConfigResponse:
    return await OLTService(db, empresa_id).crear_config(body)  # type: ignore[return-value]


@router.get("/{olt_id}", response_model=OLTConfigResponse, summary="Obtener OLT")
async def obtener_olt(
    olt_id: UUID,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> OLTConfigResponse:
    return await OLTService(db, empresa_id).obtener_config(olt_id)  # type: ignore[return-value]


@router.patch("/{olt_id}", response_model=OLTConfigResponse, summary="Actualizar OLT")
async def actualizar_olt(
    olt_id: UUID,
    body: OLTConfigUpdate,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> OLTConfigResponse:
    return await OLTService(db, empresa_id).actualizar_config(olt_id, body)  # type: ignore[return-value]


@router.delete("/{olt_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar OLT")
async def eliminar_olt(
    olt_id: UUID,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> None:
    await OLTService(db, empresa_id).eliminar_config(olt_id)


# ── Operaciones ONU ───────────────────────────────────────────────────────────

@router.post(
    "/{olt_id}/onus/autorizar",
    response_model=ONUProvisionadaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Autorizar ONU",
    description="Conecta a la OLT, provisiona la ONU y guarda el registro en la base de datos.",
)
async def autorizar_onu(
    olt_id: UUID,
    body: AutorizarONURequest,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ONUProvisionadaResponse:
    usuario = current_user.get("sub", "desconocido")
    return await OLTService(db, empresa_id).autorizar_onu(olt_id, body, usuario)  # type: ignore[return-value]


@router.delete(
    "/{olt_id}/onus/{onu_id}/desautorizar",
    response_model=ONUProvisionadaResponse,
    summary="Desautorizar ONU",
    description="Elimina la ONU de la OLT y actualiza su estado en la base de datos.",
)
async def desautorizar_onu(
    olt_id: UUID,
    onu_id: UUID,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ONUProvisionadaResponse:
    usuario = current_user.get("sub", "desconocido")
    return await OLTService(db, empresa_id).desautorizar_onu(onu_id, usuario)  # type: ignore[return-value]


@router.get(
    "/{olt_id}/onus",
    response_model=list[ONUProvisionadaResponse],
    summary="Listar ONUs registradas",
    description="Retorna las ONUs almacenadas en la base de datos (no consulta el equipo en vivo).",
)
async def listar_onus(
    olt_id: UUID,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> list[ONUProvisionadaResponse]:
    return await OLTService(db, empresa_id).listar_onus(olt_id)  # type: ignore[return-value]


@router.get(
    "/{olt_id}/onus/descubiertas",
    summary="Listar ONUs descubiertas (consulta en vivo)",
    description=(
        "Conecta a la OLT y retorna las ONUs detectadas en la red óptica "
        "que aún no han sido autorizadas. Puede tardar varios segundos."
    ),
)
async def listar_onus_descubiertas(
    olt_id: UUID,
    db: AsyncSession = Depends(get_db),
    empresa_id: UUID = Depends(get_empresa_id),
) -> list[dict[str, Any]]:
    onus = await OLTService(db, empresa_id).listar_onus_no_autorizadas(olt_id)
    return [
        {
            "serial_number": o.serial_number,
            "frame": o.frame,
            "slot": o.slot,
            "pon_port": o.pon_port,
            "modelo": o.modelo,
            "mac_address": o.mac_address,
        }
        for o in onus
    ]
