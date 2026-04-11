from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class BaseTimestamps(BaseModel):
    """Mixin de timestamps para incluir en todos los schemas de respuesta."""
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel, Generic[T]):
    """Respuesta paginada genérica."""
    total: int
    page: int
    page_size: int
    items: list[T]
