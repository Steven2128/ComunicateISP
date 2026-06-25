import os
import uuid
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
import sqlalchemy as sa
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# ── Env vars BEFORE importing app modules so Settings() picks them up ─────────
os.environ.setdefault("FERNET_KEY", Fernet.generate_key().decode())
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-32-bytes-minimum!")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://comunicateisp:changeme@localhost:5433/comunicateisp_test",
)

# ── App imports (after env vars are set) ──────────────────────────────────────
from app.api.deps import get_db  # noqa: E402
from app.core.security import create_jwt  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.models.empresa import Empresa  # noqa: E402, F401  – registers with Base.metadata
from app.models.nodo import Nodo  # noqa: E402, F401
from app.models.olt_config import OLTConfig  # noqa: E402, F401
from app.models.onu_provisionada import ONUProvisionada  # noqa: E402, F401
from app.models.usuario import Usuario  # noqa: E402, F401

_TEST_DB_URL = os.environ["DATABASE_URL"]


# ── Database fixtures ─────────────────────────────────────────────────────────


@pytest_asyncio.fixture(scope="session")
async def engine():
    """
    Session-scoped engine: creates all tables once at the start of the test
    run and drops them at the end.
    """
    eng = create_async_engine(_TEST_DB_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Function-scoped async session.

    Uses a normal session from the pool (no shared connection tricks).
    Data written by fixtures/handlers is real — the 'cleanup' autouse
    fixture truncates tables after each test so the DB stays clean.
    """
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture(autouse=True)
async def cleanup_tables(engine) -> AsyncGenerator[None, None]:
    """
    Truncates all tenant tables after every test so data never
    accumulates between tests.  Runs even if the test fails.
    """
    yield
    async with engine.begin() as conn:
        await conn.execute(
            sa.text(
                "TRUNCATE TABLE nodos, olt_configs, onus_provisionadas, usuarios, empresas "
                "RESTART IDENTITY CASCADE"
            )
        )


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    Async HTTP test client wired to the test session.

    The `get_db` dependency is overridden so every request handler uses the
    same session as the test — no separate DB connection, no committed data.
    """
    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


# ── Fixed UUIDs for deterministic tenant isolation tests ─────────────────────


@pytest.fixture
def empresa_id_a() -> uuid.UUID:
    return uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")


@pytest.fixture
def empresa_id_b() -> uuid.UUID:
    return uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")


@pytest.fixture
def user_id_a() -> uuid.UUID:
    return uuid.UUID("11111111-1111-1111-1111-111111111111")


@pytest.fixture
def user_id_b() -> uuid.UUID:
    return uuid.UUID("22222222-2222-2222-2222-222222222222")


# ── JWT fixtures ──────────────────────────────────────────────────────────────


@pytest.fixture
def token_empresa_a(empresa_id_a: uuid.UUID, user_id_a: uuid.UUID) -> str:
    return create_jwt(empresa_id=empresa_id_a, user_id=user_id_a, role="admin")


@pytest.fixture
def token_empresa_b(empresa_id_b: uuid.UUID, user_id_b: uuid.UUID) -> str:
    return create_jwt(empresa_id=empresa_id_b, user_id=user_id_b, role="admin")


@pytest.fixture
def token_superadmin(user_id_a: uuid.UUID) -> str:
    return create_jwt(empresa_id=None, user_id=user_id_a, role="superadmin")


@pytest.fixture
def auth_headers_a(token_empresa_a: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_empresa_a}"}


@pytest.fixture
def auth_headers_b(token_empresa_b: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_empresa_b}"}


@pytest.fixture
def auth_headers_superadmin(token_superadmin: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_superadmin}"}
