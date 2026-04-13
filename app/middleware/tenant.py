import structlog
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.security import decode_jwt

logger = structlog.get_logger()


class TenantLoggingMiddleware:
    """
    Middleware de observabilidad multi-tenant (ASGI puro).

    Extrae empresa_id del token JWT (si existe) y lo vincula al contexto
    de structlog para que TODOS los logs emitidos durante esa request
    incluyan automáticamente el campo empresa_id.

    Implementado como middleware ASGI puro (no BaseHTTPMiddleware) para
    evitar el bug conocido de BaseHTTPMiddleware con asyncpg donde el
    streaming de respuestas causa 'another operation is in progress'.

    IMPORTANTE: Este middleware NO aplica control de acceso.
    La autorización es responsabilidad exclusiva de las dependencias
    FastAPI (get_empresa_id en app/api/deps.py).
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        empresa_id: str | None = None

        # Extraer el header Authorization de los headers del scope
        headers = dict(scope.get("headers", []))
        auth_header = headers.get(b"authorization", b"").decode()
        if auth_header.startswith("Bearer "):
            payload = decode_jwt(auth_header[7:])
            if payload:
                empresa_id = payload.get("empresa_id")

        # Vincula empresa_id a structlog para toda la duración de la request
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            empresa_id=empresa_id,
            method=scope.get("method", ""),
            path=scope.get("path", ""),
        )

        # Pasar directamente a la app sin buffering (evita el bug de BaseHTTPMiddleware)
        await self.app(scope, receive, send)

