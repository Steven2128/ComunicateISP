import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.security import decode_jwt

logger = structlog.get_logger()


class TenantLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware de observabilidad multi-tenant.

    Extrae empresa_id del token JWT (si existe) y lo vincula al contexto
    de structlog para que TODOS los logs emitidos durante esa request
    incluyan automáticamente el campo empresa_id.

    IMPORTANTE: Este middleware NO aplica control de acceso.
    La autorización es responsabilidad exclusiva de las dependencias
    FastAPI (get_empresa_id en app/api/deps.py).
    """

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        empresa_id: str | None = None

        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            payload = decode_jwt(auth_header[7:])
            if payload:
                empresa_id = payload.get("empresa_id")

        # Disponible para cualquier código downstream que lea request.state
        request.state.empresa_id = empresa_id

        # Vincula empresa_id a structlog para toda la duración de la request
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            empresa_id=empresa_id,
            method=request.method,
            path=request.url.path,
        )

        response = await call_next(request)
        return response
