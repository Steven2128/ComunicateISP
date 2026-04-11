import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
import re


class EmpresaCreate(BaseModel):
    nombre: str = Field(max_length=200)
    slug: str = Field(max_length=100, pattern=r"^[a-z0-9-]+$")
    nit: str | None = Field(default=None, max_length=30)
    max_clientes: int | None = Field(default=None, gt=0)

    @field_validator("slug")
    @classmethod
    def slug_lowercase(cls, v: str) -> str:
        return v.lower()


class EmpresaUpdate(BaseModel):
    nombre: str | None = Field(default=None, max_length=200)
    slug: str | None = Field(default=None, max_length=100, pattern=r"^[a-z0-9-]+$")
    nit: str | None = Field(default=None, max_length=30)
    activa: bool | None = None
    max_clientes: int | None = Field(default=None, gt=0)


class EmpresaResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    slug: str
    nit: str | None
    activa: bool
    max_clientes: int | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
