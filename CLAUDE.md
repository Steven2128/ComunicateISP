# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

ComunicateISP is a multi-tenant ISP management platform (WISP/FTTH) built with FastAPI. It provisions subscribers on MikroTik routers via REST API and manages ONU/ONT authorization on multi-brand OLTs (Huawei, ZTE, Fiberhome, CDATA). No Hotspot management.

## Stack

- **Python 3.11+** — all code must be async (async/await)
- **FastAPI** with Pydantic v2 for validation
- **PostgreSQL** with SQLAlchemy 2.0 async (asyncpg driver)
- **Alembic** for migrations (async mode)
- **httpx** for MikroTik RouterOS v7 REST API calls
- **asyncssh** for OLT CLI automation (not Netmiko — it's sync)
- **PyJWT** for authentication, **Fernet** for credential encryption

## Commands

```bash
# Install dependencies
pip install -e ".[dev]"

# Run dev server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Database migrations
alembic upgrade head              # apply all migrations
alembic revision --autogenerate -m "description"  # generate migration

# Tests
pytest tests/ -v --asyncio-mode=auto        # all tests
pytest tests/test_api/test_nodos.py -v      # single test file
pytest tests/ -k "test_tenant" -v           # tests matching pattern

# Linting and type checking
ruff check app/ tests/
ruff format app/ tests/
mypy app/
```

## Architecture

### Multi-Tenant Model (Shared Schema)

Every tenant-scoped table has an `empresa_id` UUID column with a foreign key to `empresas`. Tenant isolation is enforced at three levels:

1. **FastAPI dependency** `get_empresa_id()` in `app/api/deps.py` — extracts empresa_id from JWT claims
2. **Query helper** `tenant_query(session, Model, empresa_id)` in `app/models/base.py` — returns a pre-filtered `select()`. All service methods MUST use this instead of raw `select(Model)`
3. **Logging middleware** in `app/middleware/tenant.py` — binds empresa_id to structlog context for observability

**Critical rule:** Never use `select(Model)` directly for tenant-scoped models. Always use `tenant_query()` or explicitly filter by `empresa_id`.

### OLT Driver Layer (Factory Pattern)

`app/drivers/olt/` implements a vendor-agnostic OLT interface:

- `base.py` — `OLTDriver` ABC defining: `autorizar_onu()`, `desautorizar_onu()`, `obtener_estado_onu()`, `listar_onus()`
- `factory.py` — `OLTDriverFactory.create(brand, config)` returns the correct driver
- `{huawei,zte,fiberhome,cdata}.py` — concrete implementations

All drivers use `async with driver:` context manager pattern for session lifecycle.

### MikroTik Integration

`app/drivers/mikrotik/client.py` — async httpx client targeting RouterOS v7 REST API (`/rest/` endpoints). Uses HTTP Basic Auth over TLS. Key operations: PPPoE secret CRUD and Simple Queue CRUD.

### Credential Storage

Router and OLT passwords are stored Fernet-encrypted in the database. Use `encrypt_field()` / `decrypt_field()` from `app/core/security.py`. The `FERNET_KEY` lives in `.env` only.

## Key Conventions

- **Language:** code in English, domain terms in Spanish (empresa, nodo, autorizar_onu, etc.)
- **Models:** SQLAlchemy 2.0 style with `mapped_column`. All tenant models inherit `TenantMixin`
- **Schemas:** Pydantic v2 models in `app/schemas/`, named `{Entity}Create`, `{Entity}Update`, `{Entity}Response`
- **Services:** `app/services/{entity}_service.py` — constructed with `(db: AsyncSession, empresa_id: UUID)`
- **Routes:** dependency injection chain: `get_db()` + `get_empresa_id()` → service instantiation in route handler
- **PostgreSQL types:** use `INET` for IPs, `MACADDR` for MACs, native ENUMs for fixed sets
- **MikroTik REST verbs:** PUT = create, PATCH = update, DELETE = remove, POST = command execution
