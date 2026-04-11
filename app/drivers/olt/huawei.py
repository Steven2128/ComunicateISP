import asyncio
import re
from typing import Optional

import asyncssh

from app.core.exceptions import OLTConnectionError, OLTDriverError, ONUNotFoundError
from app.drivers.olt.base import AutorizarONUParams, OLTConnectionConfig, OLTDriver, ONUInfo
from app.models.base import OnuEstado

# Patrones de prompt por modo CLI de Huawei MA56xx
_PROMPT_LOGIN = re.compile(r"(?:Login|Username|Password)\s*:", re.IGNORECASE)
_PROMPT_USER = re.compile(r"[A-Z0-9\-]+>\s*$", re.MULTILINE)
_PROMPT_ENABLE = re.compile(r"[A-Z0-9\-]+#\s*$", re.MULTILINE)
_PROMPT_CONFIG = re.compile(r"[A-Z0-9\-]+\(config[^\)]*\)#\s*$", re.MULTILINE)
_PROMPT_ANY = re.compile(r"[A-Z0-9\-]+(?:\([^\)]+\))?[>#]\s*$", re.MULTILINE)

# Parsers de salida CLI
_RE_ONU_AUTOFIND = re.compile(
    r"(\d+)\s+(\w{4}-\w{8}|\w{12,16})\s+(\S+)\s+(\S.*?)$",
    re.MULTILINE,
)
_RE_ONU_INFO = re.compile(
    r"F/S/P\s*:\s*(\d+)/(\d+)/(\d+).*?ONT-ID\s*:\s*(\d+).*?Serial number\s*:\s*(\S+).*?"
    r"Run state\s*:\s*(\S+)",
    re.DOTALL | re.IGNORECASE,
)
_RE_OPTICAL = re.compile(
    r"Rx optical power\(dBm\)\s*:\s*([-\d.]+).*?"
    r"Tx optical power\(dBm\)\s*:\s*([-\d.]+)",
    re.DOTALL | re.IGNORECASE,
)


class HuaweiDriver(OLTDriver):
    """
    Driver para OLTs Huawei SmartAX (series MA5608T, MA5683T, MA5800).

    CLI sobre SSH. Flujo de autenticación:
      1. Conectar SSH → esperar prompt de usuario
      2. Ingresar 'enable' (o password de enable si está configurado)
      3. Ingresar 'config' para modo configuración
      4. Operar en modo config

    Comandos clave:
      Autorizar : interface gpon {f}/{s} → ont add {pon} {id} sn-auth {sn} ...
      Eliminar  : interface gpon {f}/{s} → ont delete {pon} {id}
      Estado    : display ont info {f} {s} {p} {id}
      Óptico    : display ont optical-info {f}/{s}/{p} {id}
      Descubrir : display ont autofind {pon} (dentro de interface gpon)
    """

    def __init__(self, config: OLTConnectionConfig) -> None:
        super().__init__(config)
        self._conn: Optional[asyncssh.SSHClientConnection] = None
        self._process: Optional[asyncssh.SSHClientProcess] = None  # type: ignore[type-arg]

    async def conectar(self) -> None:
        try:
            self._conn = await asyncssh.connect(
                host=self._config.host,
                port=self._config.port,
                username=self._config.username,
                password=self._config.password,
                known_hosts=None,
                connect_timeout=15,
            )
            self._process = await self._conn.create_process(
                term_type="vt100",
                encoding="utf-8",
            )
            # Esperar prompt inicial y entrar a modo config
            await self._read_until(_PROMPT_ANY)
            if self._config.enable_password:
                await self._send_raw("enable\n")
                await self._read_until(re.compile(r"Password\s*:", re.IGNORECASE))
                await self._send_raw(self._config.enable_password + "\n")
            await self._read_until(_PROMPT_ENABLE)
            await self._send_raw("config\n")
            await self._read_until(_PROMPT_CONFIG)
            self._connected = True
        except asyncssh.Error as e:
            raise OLTConnectionError(
                f"No se pudo conectar por SSH: {e}",
                brand="huawei",
                host=self._config.host,
            ) from e

    async def desconectar(self) -> None:
        try:
            if self._process:
                self._process.stdin.write("quit\nquit\n")
                self._process.close()
        except Exception:
            pass
        finally:
            if self._conn:
                self._conn.close()
            self._connected = False

    async def autorizar_onu(self, params: AutorizarONUParams) -> ONUInfo:
        # 1. Entrar al contexto de interfaz GPON
        await self._send_command(f"interface gpon {params.frame}/{params.slot}")

        # 2. Obtener próximo onu_id disponible en este puerto PON
        autofind_out = await self._send_command(
            f"display ont autofind {params.pon_port}"
        )
        next_id = self._parse_next_onu_id(autofind_out)

        # 3. Autorizar ONU
        cmd = (
            f"ont add {params.pon_port} {next_id} "
            f"sn-auth {params.serial_number} omci "
            f"ont-lineprofile-id {params.perfil_linea} "
            f"ont-srvprofile-id {params.perfil_servicio}"
        )
        if params.descripcion:
            cmd += f' desc "{params.descripcion}"'
        await self._send_command(cmd)

        # 4. Configurar VLAN nativa si se especifica
        if params.vlan_id:
            await self._send_command(
                f"ont port native-vlan {params.pon_port} {next_id} "
                f"eth 1 vlan {params.vlan_id} priority 0"
            )

        await self._send_command("quit")  # salir del contexto de interfaz

        return ONUInfo(
            serial_number=params.serial_number,
            frame=params.frame,
            slot=params.slot,
            pon_port=params.pon_port,
            onu_id=next_id,
            estado=OnuEstado.AUTORIZADA,
            descripcion=params.descripcion,
        )

    async def desautorizar_onu(
        self, frame: int, slot: int, pon_port: int, onu_id: int
    ) -> None:
        await self._send_command(f"interface gpon {frame}/{slot}")
        await self._send_command(f"ont delete {pon_port} {onu_id}")
        await self._send_command("quit")

    async def obtener_estado_onu(
        self, frame: int, slot: int, pon_port: int, onu_id: int
    ) -> ONUInfo:
        info_out = await self._send_command(
            f"display ont info {frame} {slot} {pon_port} {onu_id}"
        )
        optical_out = await self._send_command(
            f"display ont optical-info {frame}/{slot}/{pon_port} {onu_id}"
        )
        return self._parse_onu_detail(info_out, optical_out, frame, slot, pon_port, onu_id)

    async def listar_onus(
        self,
        frame: int = 0,
        slot: Optional[int] = None,
        pon_port: Optional[int] = None,
    ) -> list[ONUInfo]:
        if slot is not None and pon_port is not None:
            cmd = f"display ont info {frame} {slot} {pon_port} all"
        elif slot is not None:
            cmd = f"display ont info {frame} {slot} all"
        else:
            cmd = "display ont info all"
        output = await self._send_command(cmd)
        return self._parse_onu_list(output, frame)

    # ── Helpers de comunicación ───────────────────────────────────────────────

    async def _send_command(self, cmd: str, timeout: float = 20.0) -> str:
        """Envía un comando CLI y espera el prompt de respuesta."""
        await self._send_raw(cmd + "\n")
        return await self._read_until(_PROMPT_ANY, timeout=timeout)

    async def _send_raw(self, text: str) -> None:
        assert self._process is not None
        self._process.stdin.write(text)

    async def _read_until(
        self, pattern: re.Pattern[str], timeout: float = 20.0
    ) -> str:
        """Lee stdout hasta detectar el patrón (normalmente el prompt del equipo)."""
        assert self._process is not None
        buffer = ""
        try:
            async with asyncio.timeout(timeout):
                while True:
                    chunk = await self._process.stdout.read(4096)
                    if not chunk:
                        break
                    buffer += chunk
                    if pattern.search(buffer):
                        break
        except TimeoutError:
            raise OLTConnectionError(
                f"Timeout esperando respuesta del equipo (patrón: {pattern.pattern})",
                brand="huawei",
                host=self._config.host,
            )
        return buffer

    # ── Parsers de salida CLI ─────────────────────────────────────────────────

    def _parse_next_onu_id(self, autofind_output: str) -> int:
        """
        Determina el próximo onu_id disponible analizando la salida de
        'display ont autofind'. Los IDs usados ya aparecen en 'display ont info'.
        Por defecto retorna 0 si no hay ONUs en el puerto.
        """
        used_ids: set[int] = set()
        for match in re.finditer(r"^\s*(\d+)\s+", autofind_output, re.MULTILINE):
            used_ids.add(int(match.group(1)))
        next_id = 0
        while next_id in used_ids:
            next_id += 1
        return next_id

    def _parse_onu_detail(
        self,
        info_output: str,
        optical_output: str,
        frame: int,
        slot: int,
        pon_port: int,
        onu_id: int,
    ) -> ONUInfo:
        """Parsea la salida combinada de 'display ont info' y 'display ont optical-info'."""
        serial = ""
        estado = OnuEstado.OFFLINE
        rx_dbm: Optional[float] = None
        tx_dbm: Optional[float] = None

        sn_match = re.search(r"Serial number\s*:\s*(\S+)", info_output, re.IGNORECASE)
        if sn_match:
            serial = sn_match.group(1)

        state_match = re.search(r"Run state\s*:\s*(\S+)", info_output, re.IGNORECASE)
        if state_match:
            raw = state_match.group(1).lower()
            estado = OnuEstado.AUTORIZADA if raw in ("online", "working") else OnuEstado.OFFLINE

        rx_match = re.search(r"Rx optical power\(dBm\)\s*:\s*([-\d.]+)", optical_output, re.IGNORECASE)
        tx_match = re.search(r"Tx optical power\(dBm\)\s*:\s*([-\d.]+)", optical_output, re.IGNORECASE)
        if rx_match:
            rx_dbm = float(rx_match.group(1))
        if tx_match:
            tx_dbm = float(tx_match.group(1))

        return ONUInfo(
            serial_number=serial,
            frame=frame,
            slot=slot,
            pon_port=pon_port,
            onu_id=onu_id,
            estado=estado,
            rx_power_dbm=rx_dbm,
            tx_power_dbm=tx_dbm,
        )

    def _parse_onu_list(self, output: str, frame: int) -> list[ONUInfo]:
        """Parsea la salida de 'display ont info ... all'."""
        onus: list[ONUInfo] = []
        # Patrón para tabla de ONUs Huawei:
        # F/S/P   ONT-ID  SN            ...  Run State
        row_re = re.compile(
            r"(\d+)/(\d+)/(\d+)\s+(\d+)\s+(\w+)\s+\S+\s+(\S+)", re.MULTILINE
        )
        for m in row_re.finditer(output):
            f, s, p, oid, sn, state = m.groups()
            raw_state = state.lower()
            estado = OnuEstado.AUTORIZADA if raw_state in ("online", "working") else OnuEstado.OFFLINE
            onus.append(ONUInfo(
                serial_number=sn,
                frame=int(f),
                slot=int(s),
                pon_port=int(p),
                onu_id=int(oid),
                estado=estado,
            ))
        return onus
