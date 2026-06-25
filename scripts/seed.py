"""
Seed de datos de desarrollo para ComunicateISP.

Crea:
  - 1 superadmin  (sin empresa)
  - 1 empresa de prueba  (slug: demo)
  - 1 admin de la empresa
  - 1 nodo MikroTik de prueba

Uso:
    python scripts/seed.py

Es idempotente: si los registros ya existen los omite sin error.
"""

import asyncio
import os
import sys

# Permite importar app.* desde la raíz del proyecto
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv

load_dotenv()

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.security import encrypt_field, hash_password
from app.models.base import NodoTipo
from app.models.empresa import Empresa
from app.models.nodo import Nodo
from app.models.usuario import Usuario, UsuarioRol

# ── Datos de seed ─────────────────────────────────────────────────────────────

SUPERADMIN = {
    "email": "superadmin@comunicateisp.local",
    "username": "superadmin",
    "password": "Admin1234!",
    "nombre_completo": "Super Administrador",
    "rol": UsuarioRol.SUPERADMIN,
}

EMPRESA = {
    "nombre": "ISP Demo",
    "slug": "demo",
    "nit": "900000001-0",
    "max_clientes": None,
}

ADMIN = {
    "email": "admin@demo.local",
    "username": "admin",
    "password": "Admin1234!",
    "nombre_completo": "Administrador Demo",
    "rol": UsuarioRol.ADMIN,
}

NODO = {
    "nombre": "MikroTik Principal",
    "tipo": NodoTipo.MIKROTIK,
    "ip_gestion": "192.168.88.1",
    "ubicacion": "Sala de servidores",
    "mk_usuario": "admin",
    "mk_password": "mikrotik",
    "mk_puerto_api": 443,
    "mk_use_ssl": True,
}


# ── Helpers ───────────────────────────────────────────────────────────────────


async def get_or_create_empresa(session: sa.ext.asyncio.AsyncSession) -> Empresa:  # type: ignore[name-defined]
    result = await session.execute(
        sa.select(Empresa).where(Empresa.slug == EMPRESA["slug"])
    )
    empresa = result.scalar_one_or_none()
    if empresa is None:
        empresa = Empresa(**EMPRESA)
        session.add(empresa)
        await session.flush()
        print(f"  [+] Empresa creada: {empresa.nombre} (id={empresa.id})")
    else:
        print(f"  [=] Empresa ya existe: {empresa.nombre} (id={empresa.id})")
    return empresa


async def get_or_create_usuario(
    session: sa.ext.asyncio.AsyncSession,  # type: ignore[name-defined]
    data: dict,
    empresa_id=None,
) -> Usuario:
    result = await session.execute(
        sa.select(Usuario).where(Usuario.email == data["email"])
    )
    usuario = result.scalar_one_or_none()
    if usuario is None:
        usuario = Usuario(
            email=data["email"],
            username=data["username"],
            hashed_password=hash_password(data["password"]),
            nombre_completo=data.get("nombre_completo"),
            rol=data["rol"],
            empresa_id=empresa_id,
        )
        session.add(usuario)
        await session.flush()
        print(f"  [+] Usuario creado: {usuario.email} ({usuario.rol})")
    else:
        print(f"  [=] Usuario ya existe: {usuario.email} ({usuario.rol})")
    return usuario


async def get_or_create_nodo(
    session: sa.ext.asyncio.AsyncSession,  # type: ignore[name-defined]
    empresa_id,
) -> Nodo:
    result = await session.execute(
        sa.select(Nodo).where(
            Nodo.empresa_id == empresa_id,
            Nodo.nombre == NODO["nombre"],
        )
    )
    nodo = result.scalar_one_or_none()
    if nodo is None:
        nodo = Nodo(
            empresa_id=empresa_id,
            nombre=NODO["nombre"],
            tipo=NODO["tipo"],
            ip_gestion=NODO["ip_gestion"],
            ubicacion=NODO["ubicacion"],
            mk_usuario=NODO["mk_usuario"],
            mk_password=encrypt_field(NODO["mk_password"]),
            mk_puerto_api=NODO["mk_puerto_api"],
            mk_use_ssl=NODO["mk_use_ssl"],
        )
        session.add(nodo)
        await session.flush()
        print(f"  [+] Nodo creado: {nodo.nombre} ({nodo.ip_gestion})")
    else:
        print(f"  [=] Nodo ya existe: {nodo.nombre} ({nodo.ip_gestion})")
    return nodo


# ── Main ──────────────────────────────────────────────────────────────────────


async def seed() -> None:
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async with Session() as session, session.begin():
        print("\n=== Seed: Superadmin ===")
        await get_or_create_usuario(session, SUPERADMIN, empresa_id=None)

        print("\n=== Seed: Empresa demo ===")
        empresa = await get_or_create_empresa(session)

        print("\n=== Seed: Admin de la empresa ===")
        await get_or_create_usuario(session, ADMIN, empresa_id=empresa.id)

        print("\n=== Seed: Nodo MikroTik ===")
        await get_or_create_nodo(session, empresa.id)

    await engine.dispose()

    print("\n[OK] Seed completado.")
    print("\nCredenciales de acceso:")
    print(f"  Superadmin =>{SUPERADMIN['email']} / {SUPERADMIN['password']}")
    print(f"  Admin demo =>{ADMIN['email']} / {ADMIN['password']}")
    print(f"\nURL API: http://localhost:8000/api/docs")


if __name__ == "__main__":
    asyncio.run(seed())
