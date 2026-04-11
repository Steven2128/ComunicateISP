import asyncio
import re
from typing import Optional

import asyncssh

from app.core.exceptions import OLTConnectionError
from app.drivers.olt.base import AutorizarONUParams, OLTConnectionConfig, OLTDriver, ONUInfo
from app.models.base import OnuEstado

_PROMPT_ANY = re.compile(r"[A-Za-z0-9\-_#>]+[#>]\s*$", re.MULTILINE)

_RE_ONU_ROW = re.compile(
    r"(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\S{10,20})\s+\S+\s+(\S+)",
    re.MULTILINE,
)
_RE_RX_POWER = re.compile(r"Rx\s*Power\s*[:\(].*?([-\d.]+)\s*dBm", re.IGNORECASE)
_RE_TX_POWER = re.compile(r"Tx\s*Power\s*[:\(].*?([-\d.]+)\s*dBm", re.IGNORECASE)


class FiberhomeDriver(OLTDriver):
    """
    Driver para OLTs Fiberhome (series AN5516, AN5516-06B, AN5516-04).

    CLI sobre SSH. El CLI de Fiberhome AN5516 usa una estructura plana
    (sin modos enable/config separados) con comandos del tipo:
      add-onu epon eponolt {f}/{s}/{p} {id} type {model} password {sn}
      del-onu epon eponolt {f}/{s}/{p} {id}
      show onu state eponolt {f}/{s}/{p}
      show onu optical-power eponolt {f}/{s}/{p} ont {id}

    Los AN5516-06 más nuevos usan una sintaxis GPON:
      add-onu gpon gponolt {f}/{s}/{p} sn {sn} ...
    Esta implementación cubre la variante GPON.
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
            await self._read_until(_PROMPT_ANY)
            self._connected = True
        except asyncssh.Error as e:
            raise OLTConnectionError(
                f"No se pudo conectar por SSH: {e}",
                brand="fiberhome",
                host=self._config.host,
            ) from e

    async def desconectar(self) -> None:
        try:
            if self._process:
                self._process.stdin.write("exit\n")
                self._process.close()
        except Exception:
            pass
        finally:
            if self._conn:
                self._conn.close()
            self._connected = False

    async def autorizar_onu(self, params: AutorizarONUParams) -> ONUInfo:
        # Obtener siguiente ID disponible en el puerto
        show_out = await self._send_command(
            f"show onu state gponolt {params.frame}/{params.slot}/{params.pon_port}"
        )
        next_id = self._parse_next_onu_id(show_out)

        # Autorizar ONU con serial number (formato Fiberhome: FHTT + 8 hex)
        cmd = (
            f"add-onu gpon gponolt {params.frame}/{params.slot}/{params.pon_port} "
            f"{next_id} sn {params.serial_number} "
            f"lineprofile {params.perfil_linea} "
            f"srvprofile {params.perfil_servicio}"
        )
        if params.descripcion:
            cmd += f' alias "{params.descripcion}"'
        await self._send_command(cmd)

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
        await self._send_command(
            f"del-onu gpon gponolt {frame}/{slot}/{pon_port} {onu_id}"
        )

    async def obtener_estado_onu(
        self, frame: int, slot: int, pon_port: int, onu_id: int
    ) -> ONUInfo:
        info_out = await self._send_command(
            f"show onu info gponolt {frame}/{slot}/{pon_port} ont {onu_id}"
        )
        optical_out = await self._send_command(
            f"show onu optical-power gponolt {frame}/{slot}/{pon_port} ont {onu_id}"
        )
        return self._parse_onu_detail(info_out, optical_out, frame, slot, pon_port, onu_id)

    async def listar_onus(
        self,
        frame: int = 0,
        slot: Optional[int] = None,
        pon_port: Optional[int] = None,
    ) -> list[ONUInfo]:
        if slot is not None and pon_port is not None:
            cmd = f"show onu state gponolt {frame}/{slot}/{pon_port}"
        elif slot is not None:
            cmd = f"show onu state gponolt {frame}/{slot}"
        else:
            cmd = "show onu state"
        output = await self._send_command(cmd)
        return self._parse_onu_list(output)

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _send_command(self, cmd: str, timeout: float = 20.0) -> str:
        await self._send_raw(cmd + "\n")
        return await self._read_until(_PROMPT_ANY, timeout=timeout)

    async def _send_raw(self, text: str) -> None:
        assert self._process is not None
        self._process.stdin.write(text)

    async def _read_until(self, pattern: re.Pattern[str], timeout: float = 20.0) -> str:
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
                "Timeout esperando respuesta del equipo",
                brand="fiberhome",
                host=self._config.host,
            )
        return buffer

    def _parse_next_onu_id(self, output: str) -> int:
        used = {int(m.group(1)) for m in re.finditer(r"^\s*(\d+)\s+", output, re.MULTILINE)}
        next_id = 1
        while next_id in used:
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
        serial = ""
        estado = OnuEstado.OFFLINE
        rx_dbm: Optional[float] = None
        tx_dbm: Optional[float] = None

        sn_m = re.search(r"SN\s*:\s*(\S+)", info_output, re.IGNORECASE)
        if sn_m:
            serial = sn_m.group(1)

        state_m = re.search(r"Status\s*:\s*(\S+)", info_output, re.IGNORECASE)
        if state_m:
            estado = OnuEstado.AUTORIZADA if state_m.group(1).lower() in ("online", "up") else OnuEstado.OFFLINE

        rx_m = _RE_RX_POWER.search(optical_output)
        tx_m = _RE_TX_POWER.search(optical_output)
        if rx_m:
            rx_dbm = float(rx_m.group(1))
        if tx_m:
            tx_dbm = float(tx_m.group(1))

        return ONUInfo(
            serial_number=serial,
            frame=frame, slot=slot, pon_port=pon_port, onu_id=onu_id,
            estado=estado, rx_power_dbm=rx_dbm, tx_power_dbm=tx_dbm,
        )

    def _parse_onu_list(self, output: str) -> list[ONUInfo]:
        onus = []
        for m in _RE_ONU_ROW.finditer(output):
            f, s, p, oid, sn, state = m.groups()
            estado = OnuEstado.AUTORIZADA if state.lower() in ("online", "up") else OnuEstado.OFFLINE
            onus.append(ONUInfo(
                serial_number=sn,
                frame=int(f), slot=int(s), pon_port=int(p), onu_id=int(oid),
                estado=estado,
            ))
        return onus
