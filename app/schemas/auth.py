from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    """Estructura del payload decodificado del JWT."""
    sub: str           # user_id
    empresa_id: str | None
    role: str
