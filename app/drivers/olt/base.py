from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

from app.models.base import OnuEstado


@dataclass(frozen=True)
class OLTConnectionConfig:
    """Credenciales y parámetros de conexión para cualquier OLT."""
    host: str
    port: int
    protocol: str          # 'ssh' | 'telnet' | 'rest'
    username: str
    password: str          # ya descifrado con Fernet
    marca: str             # 'huawei' | 'zte' | 'fiberhome' | 'cdata'
    enable_password: Optional[str] = None


@dataclass(frozen=True)
class AutorizarONUParams:
    """Parámetros agnósticos de marca para autorizar una ONU."""
    serial_number: str
    frame: int
    slot: int
    pon_port: int
    perfil_linea: str
    perfil_servicio: str
    vlan_id: Optional[int] = None
    descripcion: Optional[str] = None


@dataclass
class ONUInfo:
    """
    Representación agnóstica de una ONU retornada por cualquier driver.
    Todos los campos de señal son opcionales (no todas las marcas los exponen).
    """
    serial_number: str
    frame: int
    slot: int
    pon_port: int
    estado: OnuEstado
    onu_id: Optional[int] = None
    modelo: Optional[str] = None
    mac_address: Optional[str] = None
    rx_power_dbm: Optional[float] = None
    tx_power_dbm: Optional[float] = None
    temperatura_c: Optional[float] = None
    distancia_km: Optional[float] = None
    descripcion: Optional[str] = None


class OLTDriver(ABC):
    """
    Interfaz abstracta para todos los drivers de OLT.

    Cada subclase concreta traduce estas operaciones agnósticas a los
    comandos CLI o llamadas API específicos del fabricante.

    Uso:
        config = OLTConnectionConfig(host="10.0.0.1", ...)
        driver = OLTDriverFactory.create("huawei", config)
        async with driver:
            info = await driver.autorizar_onu(params)
    """

    def __init__(self, config: OLTConnectionConfig) -> None:
        self._config = config
        self._connected: bool = False

    @abstractmethod
    async def conectar(self) -> None:
        """Establece sesión con la OLT (SSH / Telnet / REST)."""
        ...

    @abstractmethod
    async def desconectar(self) -> None:
        """Cierra la sesión de forma ordenada."""
        ...

    @abstractmethod
    async def autorizar_onu(self, params: AutorizarONUParams) -> ONUInfo:
        """
        Provisiona/autoriza una ONU en la OLT.
        Retorna ONUInfo con el onu_id asignado.
        Lanza OLTDriverError si falla.
        """
        ...

    @abstractmethod
    async def desautorizar_onu(
        self,
        frame: int,
        slot: int,
        pon_port: int,
        onu_id: int,
    ) -> None:
        """Elimina la autorización de una ONU. Lanza OLTDriverError si falla."""
        ...

    @abstractmethod
    async def obtener_estado_onu(
        self,
        frame: int,
        slot: int,
        pon_port: int,
        onu_id: int,
    ) -> ONUInfo:
        """Consulta estado actual y niveles ópticos de una ONU."""
        ...

    @abstractmethod
    async def listar_onus(
        self,
        frame: int = 0,
        slot: Optional[int] = None,
        pon_port: Optional[int] = None,
    ) -> list[ONUInfo]:
        """
        Lista ONUs. Si slot/pon_port son None, lista todo el chasis.
        Incluye tanto ONUs autorizadas como descubiertas sin provisionar.
        """
        ...

    async def __aenter__(self) -> "OLTDriver":
        await self.conectar()
        return self

    async def __aexit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        await self.desconectar()
