import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.models.base import Base

# Importar todos los modelos para que SQLAlchemy los registre en metadata.
# Alembic necesita estos imports para que --autogenerate pueda detectar cambios.
import app.models.empresa          # noqa: F401
import app.models.nodo             # noqa: F401
import app.models.olt_config       # noqa: F401
import app.models.onu_provisionada  # noqa: F401
import app.models.usuario          # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    Modo offline: genera SQL sin conectarse a la DB.
    Útil para revisar migraciones antes de aplicarlas.
    Ejecutar con: alembic upgrade head --sql
    """
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:  # type: ignore[no-untyped-def]
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Modo online: conecta a la DB y aplica migraciones directamente."""
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
