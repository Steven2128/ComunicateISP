import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.exceptions import MikroTikAPIError, OLTDriverError, TenantAccessDenied
from app.middleware.tenant import TenantLoggingMiddleware


# ── Configuración de structlog ────────────────────────────────────────────────

def _configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer() if settings.DEBUG else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.DEBUG if settings.DEBUG else logging.INFO
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
    )


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Startup / shutdown del proceso.
    Al arrancar: configura logging.
    Al apagar: libera el pool de conexiones de SQLAlchemy.
    """
    _configure_logging()
    structlog.get_logger().info("ComunicateISP arrancando", version=settings.APP_NAME)

    yield

    from app.core.database import engine
    await engine.dispose()
    structlog.get_logger().info("ComunicateISP apagado — conexiones DB liberadas")


# ── Factory de la aplicación ──────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Plataforma multi-tenant de gestión ISP (WISP/FTTH). "
            "Provisiona suscriptores en MikroTik y gestiona ONUs en OLTs multimarca."
        ),
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # ── Middlewares ───────────────────────────────────────────────────────────
    app.add_middleware(TenantLoggingMiddleware)

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)

    # ── Exception handlers ────────────────────────────────────────────────────
    _register_exception_handlers(app)

    return app


def _register_exception_handlers(app: FastAPI) -> None:
    """
    Convierte las excepciones de dominio en respuestas HTTP estandarizadas.
    Sin estos handlers, las excepciones no capturadas retornarían 500.
    """

    @app.exception_handler(TenantAccessDenied)
    async def tenant_access_denied_handler(
        request: Request, exc: TenantAccessDenied
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": str(exc)},
        )

    @app.exception_handler(OLTDriverError)
    async def olt_driver_error_handler(
        request: Request, exc: OLTDriverError
    ) -> JSONResponse:
        structlog.get_logger().error(
            "OLT driver error",
            brand=exc.brand,
            host=exc.host,
            detail=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": str(exc)},
        )

    @app.exception_handler(MikroTikAPIError)
    async def mikrotik_error_handler(
        request: Request, exc: MikroTikAPIError
    ) -> JSONResponse:
        structlog.get_logger().error(
            "MikroTik API error",
            method=exc.method,
            path=exc.path,
            status_code=exc.status_code,
            detail=exc.detail,
        )
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": f"Error en router MikroTik: {exc.detail}"},
        )


# ── Instancia global ──────────────────────────────────────────────────────────

app = create_app()
