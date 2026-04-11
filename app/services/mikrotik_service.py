from uuid import UUID

import sqlalchemy as sa
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decrypt_field
from app.drivers.mikrotik.client import MikroTikCredentials, MikroTikRestClient
from app.models.base import tenant_query
from app.models.nodo import Nodo
from app.schemas.mikrotik import ProvisionarClienteResponse


class MikroTikService:
    """
    Servicio tenant-scoped para operaciones MikroTik.

    Recupera las credenciales del nodo desde la DB (filtrado por empresa_id),
    descifra el password con Fernet y construye el MikroTikRestClient.

    Todos los métodos verifican que el nodo pertenezca a la empresa del token
    — un nodo de otra empresa simplemente no aparece en la query (404).
    """

    def __init__(self, db: AsyncSession, empresa_id: UUID) -> None:
        self._db = db
        self._eid = empresa_id

    async def _get_client(self, nodo_id: UUID) -> MikroTikRestClient:
        """
        Carga el nodo (tenant-scoped), valida que tenga credenciales MikroTik
        y retorna un cliente listo para usar como context manager.
        """
        stmt = tenant_query(self._db, Nodo, self._eid).where(Nodo.id == nodo_id)
        result = await self._db.execute(stmt)
        nodo = result.scalar_one_or_none()

        if nodo is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Nodo no encontrado",
            )
        if not nodo.mk_usuario or not nodo.mk_password:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"El nodo '{nodo.nombre}' no tiene credenciales MikroTik configuradas",
            )

        creds = MikroTikCredentials(
            host=str(nodo.ip_gestion),
            port=nodo.mk_puerto_api,
            username=nodo.mk_usuario,
            password=decrypt_field(nodo.mk_password),
            use_ssl=nodo.mk_use_ssl,
        )
        return MikroTikRestClient(creds)

    async def provisionar_cliente(
        self,
        nodo_id: UUID,
        username: str,
        password: str,
        profile: str,
        max_limit: str,
        remote_address: str | None = None,
        comment: str | None = None,
    ) -> ProvisionarClienteResponse:
        """
        Flujo completo de aprovisionamiento WISP:
          1. Crea PPPoE secret
          2. Crea Simple Queue apuntando a la interfaz PPPoE del usuario
          Si la creación de la queue falla, limpia el secret para no dejar
          datos huérfanos en RouterOS.
        """
        client = await self._get_client(nodo_id)
        secret_id: str | None = None

        async with client:
            # 1. Crear PPPoE secret
            secret = await client.crear_pppoe_secret(
                name=username,
                password=password,
                profile=profile,
                remote_address=remote_address,
                comment=comment,
            )
            secret_id = secret[".id"]

            # 2. Crear Simple Queue — en caso de fallo, limpiar el secret
            try:
                queue = await client.crear_simple_queue(
                    name=f"queue-{username}",
                    # Notación RouterOS para la interfaz PPPoE del usuario
                    target=f"<pppoe-{username}>",
                    max_limit=max_limit,
                    comment=comment,
                )
            except Exception:
                # Rollback manual: eliminar el secret ya creado
                await client.eliminar_pppoe_secret(secret_id)
                raise

        return ProvisionarClienteResponse(
            username=username,
            secret_id=secret_id,
            queue_id=queue[".id"],
        )

    async def desprovisionar_cliente(
        self,
        nodo_id: UUID,
        username: str,
    ) -> None:
        """
        Elimina el PPPoE secret y la Simple Queue asociada al usuario.
        Opera en modo best-effort: si alguno ya no existe, continúa.
        """
        client = await self._get_client(nodo_id)

        async with client:
            # Eliminar PPPoE secret
            secret = await client.obtener_pppoe_secret(username)
            if secret:
                await client.eliminar_pppoe_secret(secret[".id"])

            # Eliminar Simple Queue
            queue = await client.obtener_simple_queue(f"queue-{username}")
            if queue:
                await client.eliminar_simple_queue(queue[".id"])
