from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_session
from app.core.security import decode_jwt

_bearer = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict[str, Any]:
    """
    Extrae y valida el JWT del header Authorization: Bearer <token>.
    Retorna el payload completo decodificado.
    Lanza 401 si el token es inválido, mal formado o expirado.
    """
    payload = decode_jwt(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


async def get_empresa_id(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UUID:
    """
    Extrae empresa_id del payload JWT validado.

    Este es el guardián principal del aislamiento multi-tenant:
    todos los endpoints tenant-scoped deben declarar este Depends.
    Lanza 403 si el token no contiene empresa_id (ej: superadmin
    intentando acceder a un endpoint que requiere empresa).
    """
    raw = current_user.get("empresa_id")
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Este endpoint requiere un token con empresa_id",
        )
    try:
        return UUID(raw)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="empresa_id en el token no es un UUID válido",
        ) from err


async def require_superadmin(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Dependencia para endpoints exclusivos de superadmin.
    Lanza 403 si el rol del token no es 'superadmin'.
    """
    if current_user.get("role") != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo superadmin puede realizar esta acción",
        )
    return current_user


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Provee una sesión async de SQLAlchemy.
    El commit/rollback es manejado por get_async_session().
    """
    async for session in get_async_session():
        yield session
