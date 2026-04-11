from pydantic import BaseModel, Field


class ProvisionarClienteRequest(BaseModel):
    """Datos necesarios para crear PPPoE secret + Simple Queue en MikroTik."""
    username: str = Field(max_length=100, description="Nombre de usuario PPPoE")
    password: str = Field(max_length=200, description="Contraseña PPPoE")
    profile: str = Field(max_length=100, description="Perfil PPPoE en RouterOS")
    max_limit: str = Field(
        max_length=20,
        description="Límite de velocidad upload/download. Ej: '10M/20M'",
        pattern=r"^\d+[KMG]?/\d+[KMG]?$",
    )
    remote_address: str | None = Field(
        default=None,
        description="IP fija asignada al cliente (opcional)",
    )
    comment: str | None = Field(default=None, max_length=200)


class DesprovisarClienteRequest(BaseModel):
    username: str = Field(max_length=100)


class ProvisionarClienteResponse(BaseModel):
    username: str
    secret_id: str = Field(description="ID interno en RouterOS del PPPoE secret (.id)")
    queue_id: str = Field(description="ID interno en RouterOS de la Simple Queue (.id)")
    message: str = "Cliente aprovisionado correctamente"
