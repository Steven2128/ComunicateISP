from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Aplicación
    APP_NAME: str = "ComunicateISP"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Base de datos
    DATABASE_URL: str = "postgresql+asyncpg://comunicateisp:changeme@localhost:5432/comunicateisp"

    # JWT
    JWT_SECRET_KEY: str = "change-this-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 480  # 8 horas

    # Cifrado Fernet para credenciales de equipos almacenadas en DB
    FERNET_KEY: str = ""

    # Paginación
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 200

    model_config = {"env_file": ".env", "case_sensitive": True}


settings = Settings()
