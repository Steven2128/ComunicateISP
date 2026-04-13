"""
Tests unitarios para OLTDriverFactory.

Verifican que:
  - La factory crea la clase concreta correcta para cada marca soportada.
  - La marca es insensible a mayúsculas y espacios laterales.
  - Una marca no soportada lanza ValueError con mensaje descriptivo.
  - Se puede registrar un driver externo en runtime con register().
  - marcas_soportadas() lista al menos las cuatro marcas built-in.
"""

import pytest

from app.drivers.olt.base import AutorizarONUParams, OLTConnectionConfig, OLTDriver, ONUInfo
from app.drivers.olt.cdata import CDATADriver
from app.drivers.olt.factory import OLTDriverFactory
from app.drivers.olt.fiberhome import FiberhomeDriver
from app.drivers.olt.huawei import HuaweiDriver
from app.drivers.olt.zte import ZTEDriver


@pytest.fixture
def config() -> OLTConnectionConfig:
    return OLTConnectionConfig(
        host="192.168.100.1",
        port=22,
        protocol="ssh",
        username="admin",
        password="changeme",
        marca="huawei",
    )


# ── Marcas built-in ───────────────────────────────────────────────────────────


def test_crea_driver_huawei(config: OLTConnectionConfig) -> None:
    assert isinstance(OLTDriverFactory.create("huawei", config), HuaweiDriver)


def test_crea_driver_zte(config: OLTConnectionConfig) -> None:
    assert isinstance(OLTDriverFactory.create("zte", config), ZTEDriver)


def test_crea_driver_fiberhome(config: OLTConnectionConfig) -> None:
    assert isinstance(OLTDriverFactory.create("fiberhome", config), FiberhomeDriver)


def test_crea_driver_cdata(config: OLTConnectionConfig) -> None:
    assert isinstance(OLTDriverFactory.create("cdata", config), CDATADriver)


# ── Normalización de la clave de marca ────────────────────────────────────────


def test_marca_es_insensible_a_mayusculas(config: OLTConnectionConfig) -> None:
    assert isinstance(OLTDriverFactory.create("HUAWEI", config), HuaweiDriver)
    assert isinstance(OLTDriverFactory.create("ZTE", config), ZTEDriver)


def test_marca_ignora_espacios_laterales(config: OLTConnectionConfig) -> None:
    assert isinstance(OLTDriverFactory.create("  fiberhome  ", config), FiberhomeDriver)


# ── Marca no soportada ────────────────────────────────────────────────────────


def test_marca_no_soportada_lanza_valueerror(config: OLTConnectionConfig) -> None:
    with pytest.raises(ValueError, match="Marca OLT no soportada"):
        OLTDriverFactory.create("cisco", config)


def test_mensaje_error_incluye_marcas_disponibles(config: OLTConnectionConfig) -> None:
    with pytest.raises(ValueError, match="huawei"):
        OLTDriverFactory.create("desconocida", config)


# ── Registro de driver externo ────────────────────────────────────────────────


def test_register_driver_externo_y_crear(config: OLTConnectionConfig) -> None:
    class DummyDriver(OLTDriver):
        async def conectar(self) -> None: ...
        async def desconectar(self) -> None: ...

        async def autorizar_onu(self, params: AutorizarONUParams) -> ONUInfo:  # type: ignore[override]
            ...

        async def desautorizar_onu(
            self, frame: int, slot: int, pon_port: int, onu_id: int
        ) -> None: ...

        async def obtener_estado_onu(
            self, frame: int, slot: int, pon_port: int, onu_id: int
        ) -> ONUInfo:  # type: ignore[override]
            ...

        async def listar_onus(  # type: ignore[override]
            self, frame: int = 0, slot: int | None = None, pon_port: int | None = None
        ) -> list[ONUInfo]:
            ...

    brand = "test_dummy_brand_xyz"
    OLTDriverFactory.register(brand, DummyDriver)
    driver = OLTDriverFactory.create(brand, config)
    assert isinstance(driver, DummyDriver)


def test_register_sobrescribe_driver_existente(config: OLTConnectionConfig) -> None:
    class CustomHuawei(HuaweiDriver):
        pass

    OLTDriverFactory.register("huawei_custom", CustomHuawei)
    assert isinstance(OLTDriverFactory.create("huawei_custom", config), CustomHuawei)


# ── marcas_soportadas ─────────────────────────────────────────────────────────


def test_marcas_soportadas_incluye_los_cuatro_built_in() -> None:
    marcas = OLTDriverFactory.marcas_soportadas()
    for expected in ("huawei", "zte", "fiberhome", "cdata"):
        assert expected in marcas


def test_marcas_soportadas_retorna_lista_ordenada() -> None:
    marcas = OLTDriverFactory.marcas_soportadas()
    assert marcas == sorted(marcas)
