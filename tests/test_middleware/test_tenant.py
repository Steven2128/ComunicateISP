"""
Tests de aislamiento multi-tenant para los endpoints de nodos.

Verifican que:
  - Empresa A solo ve sus propios nodos.
  - Empresa B no puede acceder a los nodos de empresa A (ni por ID ni en listado).
  - Peticiones sin token / con token inválido son rechazadas.
  - Un token de superadmin (sin empresa_id) no puede usar endpoints tenant-scoped.
"""

import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.empresa import Empresa


# ── Fixture: inserta las dos empresas en la sesión de prueba ──────────────────


@pytest_asyncio.fixture
async def dos_empresas(
    db_session: AsyncSession,
    empresa_id_a: uuid.UUID,
    empresa_id_b: uuid.UUID,
) -> None:
    """
    Persiste empresa A y empresa B dentro de la transacción de prueba.
    Como db_session nunca hace commit, los datos desaparecen al terminar el test.
    """
    db_session.add(Empresa(id=empresa_id_a, nombre="Empresa A", slug="empresa-a"))
    db_session.add(Empresa(id=empresa_id_b, nombre="Empresa B", slug="empresa-b"))
    await db_session.commit()


# ── Caso positivo: empresa A ve sus propios nodos ─────────────────────────────


async def test_empresa_a_puede_crear_y_listar_sus_nodos(
    client: AsyncClient,
    dos_empresas: None,
    auth_headers_a: dict[str, str],
) -> None:
    payload = {"nombre": "Nodo A1", "tipo": "mikrotik", "ip_gestion": "10.0.0.1"}

    create_resp = await client.post("/api/v1/nodos/", json=payload, headers=auth_headers_a)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["nombre"] == "Nodo A1"

    list_resp = await client.get("/api/v1/nodos/", headers=auth_headers_a)
    assert list_resp.status_code == 200
    ids = [n["id"] for n in list_resp.json()]
    assert created["id"] in ids


# ── Aislamiento por ID: empresa B obtiene 404 sobre nodo de empresa A ─────────


async def test_empresa_b_no_puede_leer_nodo_de_empresa_a_por_id(
    client: AsyncClient,
    dos_empresas: None,
    auth_headers_a: dict[str, str],
    auth_headers_b: dict[str, str],
) -> None:
    # Empresa A crea un nodo
    payload = {"nombre": "Nodo Privado A", "tipo": "olt", "ip_gestion": "10.0.1.1"}
    create_resp = await client.post("/api/v1/nodos/", json=payload, headers=auth_headers_a)
    assert create_resp.status_code == 201
    nodo_id = create_resp.json()["id"]

    # Empresa B intenta leerlo por ID → 404
    get_resp = await client.get(f"/api/v1/nodos/{nodo_id}", headers=auth_headers_b)
    assert get_resp.status_code == 404


# ── Aislamiento en listado: empresa B no ve nodos de empresa A ────────────────


async def test_empresa_b_no_ve_nodos_de_empresa_a_en_listado(
    client: AsyncClient,
    dos_empresas: None,
    auth_headers_a: dict[str, str],
    auth_headers_b: dict[str, str],
) -> None:
    # Empresa A crea un nodo
    payload = {"nombre": "Nodo Solo A", "tipo": "mixto", "ip_gestion": "172.16.0.1"}
    create_resp = await client.post("/api/v1/nodos/", json=payload, headers=auth_headers_a)
    assert create_resp.status_code == 201
    nodo_id_a = create_resp.json()["id"]

    # Empresa B lista sus nodos → no debe aparecer el nodo de A
    list_resp = await client.get("/api/v1/nodos/", headers=auth_headers_b)
    assert list_resp.status_code == 200
    ids_b = [n["id"] for n in list_resp.json()]
    assert nodo_id_a not in ids_b


# ── Autenticación: sin token devuelve 401 (HTTPBearer en FastAPI 0.135+ devuelve 401) ─


async def test_peticion_sin_token_retorna_401(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/nodos/")
    assert resp.status_code == 401


# ── Autenticación: token JWT inválido devuelve 401 ───────────────────────────


async def test_token_invalido_retorna_401(client: AsyncClient) -> None:
    resp = await client.get(
        "/api/v1/nodos/",
        headers={"Authorization": "Bearer esto.no.es.un.jwt.valido"},
    )
    assert resp.status_code == 401


# ── Superadmin sin empresa_id no puede usar endpoints tenant-scoped ───────────


async def test_token_superadmin_sin_empresa_retorna_403(
    client: AsyncClient,
    auth_headers_superadmin: dict[str, str],
) -> None:
    resp = await client.get("/api/v1/nodos/", headers=auth_headers_superadmin)
    assert resp.status_code == 403
