from app.drivers.olt.base import OLTConnectionConfig, OLTDriver


# Importación diferida de drivers concretos para evitar cargar asyncssh
# hasta que realmente se necesite instanciar un driver.
def _get_driver_map() -> dict[str, type[OLTDriver]]:
    from app.drivers.olt.cdata import CDATADriver
    from app.drivers.olt.fiberhome import FiberhomeDriver
    from app.drivers.olt.huawei import HuaweiDriver
    from app.drivers.olt.zte import ZTEDriver

    return {
        "huawei": HuaweiDriver,
        "zte": ZTEDriver,
        "fiberhome": FiberhomeDriver,
        "cdata": CDATADriver,
    }


# Registro mutable para drivers adicionales registrados en runtime
_EXTRA_DRIVERS: dict[str, type[OLTDriver]] = {}


class OLTDriverFactory:
    """
    Crea el driver OLT correcto según la marca de la config.

    Uso:
        config = OLTConnectionConfig(host=..., marca="huawei", ...)
        async with OLTDriverFactory.create("huawei", config) as driver:
            onus = await driver.listar_onus()
    """

    @staticmethod
    def create(brand: str, config: OLTConnectionConfig) -> OLTDriver:
        brand_key = brand.lower().strip()

        # Buscar primero en extras (permite sobrescribir drivers built-in)
        if brand_key in _EXTRA_DRIVERS:
            return _EXTRA_DRIVERS[brand_key](config)

        driver_map = _get_driver_map()
        driver_cls = driver_map.get(brand_key)
        if driver_cls is None:
            supported = ", ".join(sorted(driver_map.keys()))
            raise ValueError(
                f"Marca OLT no soportada: '{brand}'. "
                f"Marcas disponibles: {supported}"
            )
        return driver_cls(config)

    @staticmethod
    def register(brand: str, driver_cls: type[OLTDriver]) -> None:
        """
        Registra un driver externo en runtime.
        Útil para integraciones con marcas adicionales sin modificar este archivo.
        """
        _EXTRA_DRIVERS[brand.lower().strip()] = driver_cls

    @staticmethod
    def marcas_soportadas() -> list[str]:
        return sorted(list(_get_driver_map().keys()) + list(_EXTRA_DRIVERS.keys()))
