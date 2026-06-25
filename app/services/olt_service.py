from datetime import UTC
from typing import cast
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decrypt_field, encrypt_field
from app.drivers.olt.base import AutorizarONUParams, ONUInfo
from app.drivers.olt.factory import OLTDriverFactory
from app.models.base import OnuEstado, tenant_query
from app.models.olt_config import OLTConfig
from app.models.onu_provisionada import ONUProvisionada
from app.schemas.olt import AutorizarONURequest, OLTConfigCreate, OLTConfigUpdate


class OLTService:
    """
    Servicio tenant-scoped para operaciones OLT.

    Combina CRUD de configuraciones OLT y operaciones de driver
    (autorizar/desautorizar ONUs, listar estado en vivo).
    """

    def __init__(self, db: AsyncSession, empresa_id: UUID) -> None:
        self._db = db
        self._eid = empresa_id

    # ── CRUD OLT Configs ──────────────────────────────────────────────────────

    async def listar_configs(self, nodo_id: UUID | None = None) -> list[OLTConfig]:
        stmt = tenant_query(self._db, OLTConfig, self._eid)
        if nodo_id:
            stmt = stmt.where(OLTConfig.nodo_id == nodo_id)
        result = await self._db.execute(stmt.order_by(OLTConfig.ip_gestion))
        return list(result.scalars().all())

    async def obtener_config(self, olt_config_id: UUID) -> OLTConfig:
        stmt = tenant_query(self._db, OLTConfig, self._eid).where(
            OLTConfig.id == olt_config_id
        )
        result = await self._db.execute(stmt)
        config = result.scalar_one_or_none()
        if config is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Configuración OLT no encontrada",
            )
        return cast(OLTConfig, config)

    async def crear_config(self, data: OLTConfigCreate) -> OLTConfig:
        dump = data.model_dump()
        dump["password"] = encrypt_field(dump["password"])
        if dump.get("enable_password"):
            dump["enable_password"] = encrypt_field(dump["enable_password"])
        config = OLTConfig(**dump, empresa_id=self._eid)
        self._db.add(config)
        await self._db.flush()
        await self._db.refresh(config)
        return config

    async def actualizar_config(self, olt_config_id: UUID, data: OLTConfigUpdate) -> OLTConfig:
        config = await self.obtener_config(olt_config_id)
        changes = data.model_dump(exclude_none=True)
        if "password" in changes:
            changes["password"] = encrypt_field(changes["password"])
        if "enable_password" in changes:
            changes["enable_password"] = encrypt_field(changes["enable_password"])
        for field, value in changes.items():
            setattr(config, field, value)
        await self._db.flush()
        await self._db.refresh(config)
        return config

    async def eliminar_config(self, olt_config_id: UUID) -> None:
        config = await self.obtener_config(olt_config_id)
        await self._db.delete(config)
        await self._db.flush()

    # ── Operaciones de Driver ─────────────────────────────────────────────────

    async def autorizar_onu(
        self,
        olt_config_id: UUID,
        params: AutorizarONURequest,
        usuario: str,
    ) -> ONUProvisionada:
        """
        1. Conecta a la OLT vía driver correspondiente a la marca
        2. Ejecuta la autorización en el equipo
        3. Persiste el registro en onus_provisionadas
        """
        config = await self.obtener_config(olt_config_id)
        driver_params = AutorizarONUParams(
            serial_number=params.serial_number,
            frame=params.frame,
            slot=params.slot,
            pon_port=params.pon_port,
            perfil_linea=params.perfil_linea,
            perfil_servicio=params.perfil_servicio,
            vlan_id=params.vlan_id,
            descripcion=params.descripcion,
        )
        from app.drivers.olt.base import OLTConnectionConfig
        conn_config = OLTConnectionConfig(
            host=str(config.ip_gestion),
            port=config.puerto,
            protocol=config.protocolo,
            username=config.usuario,
            password=decrypt_field(config.password),
            marca=config.marca.value,
            enable_password=(
                decrypt_field(config.enable_password)
                if config.enable_password else None
            ),
        )

        async with OLTDriverFactory.create(config.marca.value, conn_config) as driver:
            onu_info: ONUInfo = await driver.autorizar_onu(driver_params)

        # Guardar en DB
        onu = ONUProvisionada(
            empresa_id=self._eid,
            olt_config_id=olt_config_id,
            frame=onu_info.frame,
            slot=onu_info.slot,
            pon_port=onu_info.pon_port,
            onu_id=onu_info.onu_id,
            serial_number=onu_info.serial_number,
            modelo_onu=onu_info.modelo,
            estado=OnuEstado.AUTORIZADA,
            perfil_linea=params.perfil_linea,
            perfil_servicio=params.perfil_servicio,
            vlan_id=params.vlan_id,
            descripcion=params.descripcion,
            autorizado_por=usuario,
        )
        self._db.add(onu)
        await self._db.flush()
        await self._db.refresh(onu)
        return onu

    async def desautorizar_onu(self, onu_id: UUID, usuario: str) -> ONUProvisionada:
        """
        1. Busca el registro en DB (tenant-scoped)
        2. Conecta a la OLT y elimina la ONU del equipo
        3. Actualiza estado en DB
        """
        stmt = tenant_query(self._db, ONUProvisionada, self._eid).where(
            ONUProvisionada.id == onu_id
        )
        result = await self._db.execute(stmt)
        onu = result.scalar_one_or_none()
        if onu is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="ONU no encontrada",
            )
        if onu.onu_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La ONU no tiene onu_id asignado (no fue autorizada por este sistema)",
            )

        config = await self.obtener_config(onu.olt_config_id)
        from app.drivers.olt.base import OLTConnectionConfig
        conn_config = OLTConnectionConfig(
            host=str(config.ip_gestion),
            port=config.puerto,
            protocol=config.protocolo,
            username=config.usuario,
            password=decrypt_field(config.password),
            marca=config.marca.value,
            enable_password=(
                decrypt_field(config.enable_password)
                if config.enable_password else None
            ),
        )

        async with OLTDriverFactory.create(config.marca.value, conn_config) as driver:
            await driver.desautorizar_onu(onu.frame, onu.slot, onu.pon_port, onu.onu_id)

        from datetime import datetime
        onu.estado = OnuEstado.DESAUTORIZADA
        onu.desautorizado_en = datetime.now(UTC)
        await self._db.flush()
        await self._db.refresh(onu)
        return cast(ONUProvisionada, onu)

    async def listar_onus(self, olt_config_id: UUID) -> list[ONUProvisionada]:
        """Lista ONUs desde la base de datos (no consulta el equipo en vivo)."""
        stmt = tenant_query(self._db, ONUProvisionada, self._eid).where(
            ONUProvisionada.olt_config_id == olt_config_id
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def listar_onus_no_autorizadas(self, olt_config_id: UUID) -> list[ONUInfo]:
        """
        Consulta la OLT en vivo y retorna las ONUs descubiertas
        que aún no han sido autorizadas por el sistema.
        """
        config = await self.obtener_config(olt_config_id)
        from app.drivers.olt.base import OLTConnectionConfig
        conn_config = OLTConnectionConfig(
            host=str(config.ip_gestion),
            port=config.puerto,
            protocol=config.protocolo,
            username=config.usuario,
            password=decrypt_field(config.password),
            marca=config.marca.value,
            enable_password=(
                decrypt_field(config.enable_password)
                if config.enable_password else None
            ),
        )

        async with OLTDriverFactory.create(config.marca.value, conn_config) as driver:
            todas = await driver.listar_onus()

        # Filtrar solo las descubiertas (sin onu_id o estado DESCUBIERTA)
        return [o for o in todas if o.estado == OnuEstado.DESCUBIERTA or o.onu_id is None]
