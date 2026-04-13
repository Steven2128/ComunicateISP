import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.base import NodoTipo


class NodoCreate(BaseModel):
    nombre: str = Field(max_length=200)
    tipo: NodoTipo
    ip_gestion: str = Field(description="Dirección IP de gestión (IPv4 o IPv6)")
    ubicacion: str | None = Field(default=None, max_length=500)
    latitud: float | None = None
    longitud: float | None = None
    # Credenciales MikroTik — requeridas cuando tipo IN (mikrotik, mixto)
    mk_usuario: str | None = Field(default=None, max_length=100)
    mk_password: str | None = Field(
        default=None,
        max_length=200,
        description="Se almacena cifrado con Fernet, nunca en texto plano",
    )
    mk_puerto_api: int = Field(default=443, gt=0, lt=65536)
    mk_use_ssl: bool = True


class NodoUpdate(BaseModel):
    nombre: str | None = Field(default=None, max_length=200)
    ip_gestion: str | None = None
    ubicacion: str | None = Field(default=None, max_length=500)
    latitud: float | None = None
    longitud: float | None = None
    mk_usuario: str | None = Field(default=None, max_length=100)
    mk_password: str | None = Field(default=None, max_length=200)
    mk_puerto_api: int | None = Field(default=None, gt=0, lt=65536)
    mk_use_ssl: bool | None = None
    activo: bool | None = None


class NodoResponse(BaseModel):
    id: uuid.UUID
    empresa_id: uuid.UUID
    nombre: str
    tipo: NodoTipo
    ip_gestion: str
    ubicacion: str | None
    latitud: float | None
    longitud: float | None
    mk_usuario: str | None
    # mk_password excluido deliberadamente de la respuesta
    mk_puerto_api: int
    mk_use_ssl: bool
    activo: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("ip_gestion", mode="before")
    @classmethod
    def coerce_ip_to_str(cls, v: object) -> str:
        """asyncpg retorna IPv4Address/IPv6Address para columnas INET — convertir a str."""
        return str(v)
