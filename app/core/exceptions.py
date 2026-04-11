from uuid import UUID


class ComunicateISPError(Exception):
    """Excepción base del proyecto."""


# ── Multi-tenant ──────────────────────────────────────────────────────────────


class TenantAccessDenied(ComunicateISPError):
    """
    Se lanza cuando un usuario intenta acceder a un recurso
    que no pertenece a su empresa_id.
    """

    def __init__(self, empresa_id: UUID | None = None) -> None:
        msg = "Acceso denegado: el recurso no pertenece a tu empresa"
        if empresa_id:
            msg += f" (empresa_id={empresa_id})"
        super().__init__(msg)


# ── OLT ───────────────────────────────────────────────────────────────────────


class OLTDriverError(ComunicateISPError):
    """Error genérico al interactuar con una OLT."""

    def __init__(self, message: str, brand: str = "", host: str = "") -> None:
        detail = message
        if brand:
            detail = f"[{brand.upper()}] {detail}"
        if host:
            detail += f" (host={host})"
        super().__init__(detail)
        self.brand = brand
        self.host = host


class OLTConnectionError(OLTDriverError):
    """No se pudo establecer sesión con la OLT."""


class ONUNotFoundError(OLTDriverError):
    """La ONU especificada no existe en la OLT."""

    def __init__(self, serial_number: str, brand: str = "", host: str = "") -> None:
        super().__init__(
            f"ONU con serial '{serial_number}' no encontrada",
            brand=brand,
            host=host,
        )
        self.serial_number = serial_number


# ── MikroTik ──────────────────────────────────────────────────────────────────


class MikroTikAPIError(ComunicateISPError):
    """Error retornado por la REST API de RouterOS v7."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        method: str = "",
        path: str = "",
    ) -> None:
        msg = f"MikroTik API {method} {path} → HTTP {status_code}: {detail}"
        super().__init__(msg)
        self.status_code = status_code
        self.detail = detail
        self.method = method
        self.path = path
