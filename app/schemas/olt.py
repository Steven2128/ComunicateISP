import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.base import OltMarca, OnuEstado


class OLTConfigCreate(BaseModel):
    nodo_id: uuid.UUID
    marca: OltMarca
    modelo: str | None = Field(default=None, max_length=100)
    ip_gestion: str = Field(description="IP de gestión de la OLT")
    puerto: int = Field(default=23, gt=0, lt=65536)
    protocolo: str = Field(default="ssh", pattern=r"^(ssh|telnet|rest)$")
    usuario: str = Field(max_length=100)
    password: str = Field(
        max_length=200,
        description="Se almacena cifrado con Fernet",
    )
    enable_password: str | None = Field(default=None, max_length=200)
    total_pons: int = Field(default=8, gt=0)
    snmp_community: str | None = Field(default=None, max_length=100)
    snmp_version: str = Field(default="2c", pattern=r"^(2c|3)$")


class OLTConfigUpdate(BaseModel):
    modelo: str | None = Field(default=None, max_length=100)
    ip_gestion: str | None = None
    puerto: int | None = Field(default=None, gt=0, lt=65536)
    protocolo: str | None = Field(default=None, pattern=r"^(ssh|telnet|rest)$")
    usuario: str | None = Field(default=None, max_length=100)
    password: str | None = Field(default=None, max_length=200)
    enable_password: str | None = Field(default=None, max_length=200)
    total_pons: int | None = Field(default=None, gt=0)
    snmp_community: str | None = Field(default=None, max_length=100)
    activo: bool | None = None


class OLTConfigResponse(BaseModel):
    id: uuid.UUID
    empresa_id: uuid.UUID
    nodo_id: uuid.UUID
    marca: OltMarca
    modelo: str | None
    ip_gestion: str
    puerto: int
    protocolo: str
    usuario: str
    # password y enable_password excluidos de la respuesta
    total_pons: int
    snmp_community: str | None
    snmp_version: str | None
    activo: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AutorizarONURequest(BaseModel):
    """Parámetros para autorizar una ONU descubierta en la OLT."""
    serial_number: str = Field(max_length=20)
    frame: int = Field(ge=0)
    slot: int = Field(ge=0)
    pon_port: int = Field(ge=0)
    perfil_linea: str = Field(max_length=100)
    perfil_servicio: str = Field(max_length=100)
    vlan_id: int | None = Field(default=None, gt=0, lt=4095)
    descripcion: str | None = Field(default=None, max_length=500)


class ONUProvisionadaResponse(BaseModel):
    id: uuid.UUID
    empresa_id: uuid.UUID
    olt_config_id: uuid.UUID
    frame: int
    slot: int
    pon_port: int
    onu_id: int | None
    serial_number: str
    mac_address: str | None
    modelo_onu: str | None
    estado: OnuEstado
    perfil_linea: str | None
    perfil_servicio: str | None
    vlan_id: int | None
    descripcion: str | None
    rx_power_dbm: float | None
    tx_power_dbm: float | None
    temperatura_c: float | None
    distancia_km: float | None
    ultima_lectura: datetime | None
    autorizado_por: str | None
    autorizado_en: datetime | None
    desautorizado_en: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
