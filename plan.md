# Plan: ComunicateISP — Plataforma de Gestión ISP (WISP/FTTH)

## Contexto

Repositorio vacío (git init limpio). El objetivo es construir una plataforma multi-tenant de gestión ISP que unifica los conceptos de Wishub y AdminOLT. La plataforma aprovisiona suscriptores en routers MikroTik (PPPoE + Queues vía REST API) y gestiona la autorización de ONU/ONT en OLTs multimarca (Huawei, ZTE, Fiberhome, CDATA). Todo el código debe ser async Python 3.11+ con FastAPI. Sin gestión de Hotspot.

---

## Paso 1: Esqueleto del Proyecto y Configuración

Crear la estructura base del proyecto y archivos de configuración.

**Archivos de configuración:**
- `pyproject.toml` — dependencias: fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, alembic, httpx, pyjwt, passlib[bcrypt], cryptography, asyncssh, pydantic-settings, structlog. Dev: pytest, pytest-asyncio, ruff, mypy
- `.env.example` — plantilla con DATABASE_URL, JWT_SECRET_KEY, FERNET_KEY
- `.gitignore` — Python, .env, __pycache__, .venv, alembic versions cache
- `docker-compose.yml` — servicio PostgreSQL 16
- `CLAUDE.md` — guía para futuras sesiones de Claude Code

**Estructura de directorios (paquetes `__init__.py`):**
```
app/
├── core/          # config, database, security, exceptions
├── models/        # SQLAlchemy models
├── schemas/       # Pydantic schemas
├── api/v1/        # route handlers
├── services/      # lógica de negocio
├── drivers/
│   ├── olt/       # abstracción OLT multimarca
│   └── mikrotik/  # cliente REST RouterOS v7
├── middleware/     # tenant logging
tests/
```

**Archivos core a implementar:**
- `app/core/config.py` — Pydantic BaseSettings (DATABASE_URL, JWT_SECRET_KEY, JWT_ALGORITHM, FERNET_KEY)
- `app/core/database.py` — AsyncEngine, async_sessionmaker, get_async_session
- `app/core/security.py` — JWT encode/decode (PyJWT), Fernet encrypt/decrypt para credenciales, bcrypt para passwords
- `app/core/exceptions.py` — Excepciones custom (TenantAccessDenied, OLTDriverError, MikroTikAPIError)

---

## Paso 2: Modelos de Base de Datos y Esquema

**ENUMs SQL:** `olt_marca` (huawei, zte, fiberhome, cdata), `onu_estado` (descubierta, autorizada, desautorizada, falla, offline), `nodo_tipo` (mikrotik, olt, mixto)

**Modelos (SQLAlchemy 2.0 mapped_column):**

- `app/models/base.py` — DeclarativeBase + `TenantMixin` (columna empresa_id con FK + índice) + función `tenant_query(session, Model, empresa_id)` que retorna `select(Model).where(Model.empresa_id == eid)`
- `app/models/empresa.py` — tabla `empresas`: id (UUID PK), nombre, slug (unique), nit, activa, max_clientes, created_at, updated_at
- `app/models/nodo.py` — tabla `nodos`: id, empresa_id (FK), nombre, tipo (nodo_tipo), ip_gestion (INET), ubicacion, latitud, longitud, mk_usuario, mk_password (Fernet-encrypted), mk_puerto_api (default 443), mk_use_ssl, activo. Índices: (empresa_id), (empresa_id, nombre) UNIQUE, (empresa_id, tipo)
- `app/models/olt_config.py` — tabla `olt_configs`: id, empresa_id (FK), nodo_id (FK→nodos), marca (olt_marca), modelo, ip_gestion (INET), puerto, protocolo, usuario, password (encrypted), enable_password, total_pons, snmp_community, activo. Índices: (empresa_id), (empresa_id, ip_gestion) UNIQUE
- `app/models/onu_provisionada.py` — tabla `onus_provisionadas`: id, empresa_id (FK), olt_config_id (FK), frame, slot, pon_port, onu_id, serial_number, mac_address (MACADDR), modelo_onu, estado (onu_estado), perfil_linea, perfil_servicio, vlan_id, descripcion, rx_power_dbm, tx_power_dbm, temperatura_c, distancia_km, ultima_lectura, autorizado_por, autorizado_en, desautorizado_en. Índices: (empresa_id, serial_number) UNIQUE, (empresa_id, estado), (olt_config_id, frame, slot, pon_port)

**Alembic:**
- `alembic.ini` configurado para asyncpg
- `migrations/env.py` con runner async importando todos los modelos
- Generar migración inicial desde modelos

---

## Paso 3: Capa de Seguridad Multi-Tenant

**Tres capas:**

1. **Dependencias FastAPI** (`app/api/deps.py`):
   - `get_current_user()` — extrae + valida JWT del header Authorization
   - `get_empresa_id()` — extrae claim empresa_id del payload JWT, retorna UUID
   - `get_db()` — yield AsyncSession con commit/rollback

2. **Middleware de logging** (`app/middleware/tenant.py`):
   - `TenantLoggingMiddleware` — extrae empresa_id del token, lo vincula a structlog context vars para observabilidad. NO aplica control de acceso (eso es responsabilidad de deps).

3. **Filtrado a nivel de query** (`app/models/base.py`):
   - `tenant_query(session, Model, empresa_id)` → select pre-filtrado
   - Cada método de servicio usa `tenant_query()` en lugar de `select(Model)` directo

**Endpoint de auth:** `app/api/v1/auth.py` — POST /login retornando JWT con claims empresa_id + user_id + role

---

## Paso 4: Schemas Pydantic y Servicios CRUD

**Schemas** (`app/schemas/`):
- `common.py` — PaginatedResponse, BaseTimestamps
- `auth.py` — LoginRequest, TokenResponse
- `empresa.py` — EmpresaCreate, EmpresaUpdate, EmpresaResponse
- `nodo.py` — NodoCreate, NodoUpdate, NodoResponse
- `olt.py` — OLTConfigCreate, OLTConfigResponse, ONUProvisionadaResponse, AutorizarONURequest
- `mikrotik.py` — PPPoESecretCreate, SimpleQueueCreate, ProvisionarClienteRequest

**Servicios** (`app/services/`):
- `empresa_service.py` — CRUD para empresas (solo superadmin)
- `nodo_service.py` — CRUD de nodos filtrado por tenant

**Rutas API** (`app/api/v1/`):
- `auth.py` — endpoint de login
- `empresas.py` — CRUD empresas (solo admin)
- `nodos.py` — CRUD nodos (tenant-scoped)
- `router.py` — agrega todos los sub-routers de v1

---

## Paso 5: Integración MikroTik v7 REST

**Cliente** (`app/drivers/mikrotik/client.py`):
- `MikroTikCredentials` dataclass — host, port, username, password, use_ssl
- `MikroTikRestClient` — async context manager usando httpx.AsyncClient
  - URL base: `https://{host}:{port}/rest`
  - Auth: HTTP Basic sobre TLS (estándar REST RouterOS v7)
  - Métodos:
    - `crear_pppoe_secret(name, password, profile, ...)` → PUT /rest/ppp/secret
    - `obtener_pppoe_secret(name)` → GET /rest/ppp/secret?name=X
    - `eliminar_pppoe_secret(id)` → DELETE /rest/ppp/secret/{.id}
    - `crear_simple_queue(name, target, max_limit, ...)` → PUT /rest/queue/simple
    - `eliminar_simple_queue(id)` → DELETE /rest/queue/simple/{.id}
  - `_request()` — handler genérico con MikroTikAPIError en respuestas no-2xx

**Servicio** (`app/services/mikrotik_service.py`):
- `MikroTikService(db, empresa_id)` — carga credenciales del nodo desde DB (tenant-scoped), desencripta, construye cliente
- `provisionar_cliente(nodo_id, username, password, profile, max_limit)` — crea PPPoE secret + Simple Queue asociada
- `desprovisionar_cliente(nodo_id, username)` — elimina ambos

**API** (`app/api/v1/mikrotik.py`):
- POST `/nodos/{nodo_id}/mikrotik/provisionar` — aprovisionamiento completo de suscriptor
- DELETE `/nodos/{nodo_id}/mikrotik/desprovisionar` — eliminación de suscriptor

---

## Paso 6: Capa de Abstracción OLT (Patrón Factory)

**Base** (`app/drivers/olt/base.py`):
- Enum `ONUEstado`, dataclass `ONUInfo` (serial, frame/slot/pon/onu_id, estado, niveles ópticos), dataclass `AutorizarONUParams`, dataclass `OLTConnectionConfig`
- ABC `OLTDriver` con métodos async: `conectar()`, `desconectar()`, `autorizar_onu(params)→ONUInfo`, `desautorizar_onu(frame,slot,pon,onu_id)`, `obtener_estado_onu(...)→ONUInfo`, `listar_onus(...)→list[ONUInfo]`
- Soporta `async with driver:` como context manager

**Factory** (`app/drivers/olt/factory.py`):
- `OLTDriverFactory.create(brand, config) → OLTDriver` — mapea string de marca a clase concreta
- `OLTDriverFactory.register(brand, cls)` — registro en runtime para extensibilidad

**Drivers concretos** (`app/drivers/olt/{huawei,zte,fiberhome,cdata}.py`):
- Cada uno implementa comandos CLI específicos de marca sobre asyncssh
- Huawei: `ont add`, `ont delete`, `display ont info/optical-info`
- ZTE: `onu add`, `show gpon onu detail-info`
- Fiberhome: set de comandos CLI AN5516
- CDATA: SNMP/REST según modelo

**Servicio** (`app/services/olt_service.py`):
- `OLTService(db, empresa_id)` — carga config OLT, desencripta credenciales, crea driver vía factory
- `autorizar_onu(olt_config_id, params)` — provisiona ONU + guarda en DB
- `desautorizar_onu(onu_id)` — elimina de OLT + actualiza estado en DB
- `listar_onus_no_autorizadas(olt_config_id)` — descubre ONUs sin provisionar

**API** (`app/api/v1/olts.py`):
- CRUD para olt_configs
- POST `/olts/{id}/onus/autorizar` — autorizar ONU
- DELETE `/olts/{id}/onus/{onu_id}/desautorizar` — desautorizar
- GET `/olts/{id}/onus` — listar todas las ONUs con estado
- GET `/olts/{id}/onus/descubiertas` — listar descubiertas/sin provisionar

---

## Paso 7: Entry Point y Router Principal

- `app/main.py` — factory `create_app()`, lifespan handler (dispose engine en shutdown), registro de middleware, inclusión de router
- `app/api/v1/router.py` — incluye sub-routers de auth, empresas, nodos, olts, mikrotik bajo `/api/v1`

---

## Paso 8: Setup de Tests

- `tests/conftest.py` — fixture async de DB de test (base de datos separada), TestClient con httpx, fixtures JWT para distintos tenants
- `tests/test_middleware/test_tenant.py` — verificar que acceso cross-tenant retorna 403/404
- `tests/test_drivers/test_olt_factory.py` — verificar que factory retorna clase de driver correcta
- `tests/test_drivers/test_mikrotik_client.py` — test con respuestas httpx mockeadas

---

## Plan de Verificación

1. **Base de datos:** Ejecutar `alembic upgrade head` contra PostgreSQL local, verificar tablas/índices creados
2. **Arranque API:** `uvicorn app.main:app --reload` — verificar que /api/docs carga con todos los endpoints
3. **Flujo auth:** POST /api/v1/auth/login → obtener JWT → usar en requests subsiguientes
4. **Aislamiento multi-tenant:** Crear 2 empresas, crear nodos en cada una, verificar que empresa A no ve nodos de empresa B
5. **MikroTik:** Con instancia RouterOS v7 de test, provisionar y desprovisionar suscriptor PPPoE
6. **OLT:** Con OLT de test (o SSH mockeado), ejecutar autorizar_onu y verificar registro ONU guardado en DB
7. **Tests:** `pytest tests/ -v --asyncio-mode=auto`

---

## Decisiones de Diseño Clave

| Decisión | Justificación |
|----------|---------------|
| Shared schema multi-tenant con `empresa_id` | Operación simple: un pool de conexiones, una ruta de migraciones, índices compuestos para rendimiento |
| Helper `tenant_query()` explícito (no auto-filtering de SQLAlchemy) | En código security-critical, explícito es más seguro y auditable en contextos async |
| Cifrado Fernet para credenciales almacenadas | Clave de cifrado solo en variables de entorno de la app, no en el proceso de DB |
| asyncssh sobre Netmiko | Nativamente async, no bloquea el event loop (Netmiko es sync) |
| empresa_id denormalizado en onus_provisionadas | Evita JOINs en queries de ONU filtradas por tenant |
| Tipos PostgreSQL nativos (INET, MACADDR) | Validación integrada y soporte de índices optimizado para datos de red |
