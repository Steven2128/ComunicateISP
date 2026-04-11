from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import jwt
from cryptography.fernet import Fernet
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _get_fernet() -> Fernet:
    if not settings.FERNET_KEY:
        raise RuntimeError("FERNET_KEY no configurado en las variables de entorno")
    return Fernet(settings.FERNET_KEY.encode())


# ── JWT ───────────────────────────────────────────────────────────────────────


def create_jwt(empresa_id: UUID | None, user_id: UUID, role: str) -> str:
    """
    Genera un JWT firmado con los claims requeridos por el sistema.
    empresa_id puede ser None para usuarios superadmin sin empresa asignada.
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "empresa_id": str(empresa_id) if empresa_id else None,
        "role": role,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_jwt(token: str) -> dict[str, Any] | None:
    """Decodifica y valida un JWT. Retorna None si es inválido o expirado."""
    try:
        return jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.PyJWTError:
        return None


# ── Cifrado de credenciales (Fernet) ─────────────────────────────────────────


def encrypt_field(value: str) -> str:
    """Cifra un campo de credencial para almacenamiento en DB (ej: passwords de routers)."""
    return _get_fernet().encrypt(value.encode()).decode()


def decrypt_field(value: str) -> str:
    """Descifra un campo de credencial recuperado de la DB."""
    return _get_fernet().decrypt(value.encode()).decode()


# ── Passwords de usuarios ─────────────────────────────────────────────────────


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)
