from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import create_jwt, verify_password
from app.models.usuario import Usuario
from app.schemas.auth import LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Iniciar sesión",
    description="Autentica con email y password. Retorna un JWT con claims empresa_id, user_id y role.",
)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    # Buscar usuario por email (identificador global único)
    result = await db.execute(
        select(Usuario).where(Usuario.email == body.email)
    )
    user = result.scalar_one_or_none()

    # Respuesta genérica para no revelar si el email existe o no
    if user is None or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.activo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario inactivo — contacta al administrador",
        )

    token = create_jwt(
        empresa_id=user.empresa_id,  # None si es superadmin
        user_id=user.id,
        role=user.rol.value,
    )
    return TokenResponse(access_token=token)
