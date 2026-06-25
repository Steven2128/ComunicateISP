from dataclasses import dataclass
from typing import Any, cast

import httpx

from app.core.exceptions import MikroTikAPIError


@dataclass(frozen=True)
class MikroTikCredentials:
    host: str
    port: int
    username: str
    password: str
    use_ssl: bool = True


class MikroTikRestClient:
    """
    Cliente async para la REST API de MikroTik RouterOS v7.

    Convenciones RouterOS REST:
      PUT    /rest/{resource}       → crear objeto, retorna el objeto creado
      PATCH  /rest/{resource}/{.id} → actualizar objeto
      DELETE /rest/{resource}/{.id} → eliminar objeto
      GET    /rest/{resource}       → listar objetos (acepta query params como filtros)
      POST   /rest/{resource}/{cmd} → ejecutar comando

    Autenticación: HTTP Basic Auth sobre TLS.
    RouterOS usa certificados auto-firmados → verify=False.

    Uso:
        async with MikroTikRestClient(creds) as client:
            secret = await client.crear_pppoe_secret(...)
    """

    def __init__(self, credentials: MikroTikCredentials) -> None:
        self._creds = credentials
        scheme = "https" if credentials.use_ssl else "http"
        self._base_url = f"{scheme}://{credentials.host}:{credentials.port}/rest"
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "MikroTikRestClient":
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            auth=(self._creds.username, self._creds.password),
            verify=False,  # RouterOS usa certificados auto-firmados
            timeout=httpx.Timeout(30.0, connect=10.0),
            headers={"Content-Type": "application/json"},
        )
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    # ── PPPoE Secrets ─────────────────────────────────────────────────────────

    async def crear_pppoe_secret(
        self,
        name: str,
        password: str,
        profile: str,
        service: str = "pppoe",
        remote_address: str | None = None,
        comment: str | None = None,
    ) -> dict[str, Any]:
        """
        Crea un PPPoE secret en RouterOS.
        RouterOS REST: PUT /rest/ppp/secret
        Retorna el objeto creado con su campo '.id'.
        """
        payload: dict[str, Any] = {
            "name": name,
            "password": password,
            "profile": profile,
            "service": service,
        }
        if remote_address:
            payload["remote-address"] = remote_address
        if comment:
            payload["comment"] = comment

        return cast("dict[str, Any]", await self._request("PUT", "/ppp/secret", json=payload))

    async def obtener_pppoe_secret(self, name: str) -> dict[str, Any] | None:
        """
        Busca un PPPoE secret por nombre de usuario.
        RouterOS REST: GET /rest/ppp/secret?name=X
        Retorna None si no existe.
        """
        results = await self._request("GET", "/ppp/secret", params={"name": name})
        if isinstance(results, list) and results:
            return cast("dict[str, Any]", results[0])
        return None

    async def eliminar_pppoe_secret(self, secret_id: str) -> None:
        """
        Elimina un PPPoE secret por su .id interno de RouterOS.
        RouterOS REST: DELETE /rest/ppp/secret/{.id}
        """
        await self._request("DELETE", f"/ppp/secret/{secret_id}")

    # ── Simple Queues ─────────────────────────────────────────────────────────

    async def crear_simple_queue(
        self,
        name: str,
        target: str,
        max_limit: str,
        burst_limit: str | None = None,
        burst_threshold: str | None = None,
        burst_time: str | None = None,
        comment: str | None = None,
    ) -> dict[str, Any]:
        """
        Crea una Simple Queue en RouterOS.
        RouterOS REST: PUT /rest/queue/simple

        target: para clientes PPPoE usar '<pppoe-username>' (notación RouterOS)
                para IP fija usar '192.168.1.1/32'
        max_limit: formato 'upload/download', ej: '5M/20M'
        """
        payload: dict[str, Any] = {
            "name": name,
            "target": target,
            "max-limit": max_limit,
        }
        if burst_limit:
            payload["burst-limit"] = burst_limit
        if burst_threshold:
            payload["burst-threshold"] = burst_threshold
        if burst_time:
            payload["burst-time"] = burst_time
        if comment:
            payload["comment"] = comment

        return cast("dict[str, Any]", await self._request("PUT", "/queue/simple", json=payload))

    async def obtener_simple_queue(self, name: str) -> dict[str, Any] | None:
        """
        Busca una Simple Queue por nombre.
        RouterOS REST: GET /rest/queue/simple?name=X
        """
        results = await self._request("GET", "/queue/simple", params={"name": name})
        if isinstance(results, list) and results:
            return cast("dict[str, Any]", results[0])
        return None

    async def eliminar_simple_queue(self, queue_id: str) -> None:
        """
        Elimina una Simple Queue por su .id interno de RouterOS.
        RouterOS REST: DELETE /rest/queue/simple/{.id}
        """
        await self._request("DELETE", f"/queue/simple/{queue_id}")

    # ── Handler genérico ──────────────────────────────────────────────────────

    async def _request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """
        Ejecuta una petición HTTP contra la REST API de RouterOS.
        Lanza MikroTikAPIError en respuestas no-2xx.
        """
        assert self._client is not None, (
            "MikroTikRestClient no está inicializado. Usar 'async with client:'."
        )

        response = await self._client.request(
            method=method,
            url=path,
            json=json,
            params=params,
        )

        if response.status_code >= 400:
            detail = response.text
            try:
                body = response.json()
                detail = body.get("detail", body.get("message", response.text))
            except Exception:
                pass
            raise MikroTikAPIError(
                status_code=response.status_code,
                detail=detail,
                method=method,
                path=path,
            )

        # DELETE y operaciones sin cuerpo retornan 204 o cuerpo vacío
        if response.status_code == 204 or not response.content:
            return None

        return response.json()
