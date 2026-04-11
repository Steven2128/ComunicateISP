from fastapi import APIRouter

from app.api.v1 import auth, empresas, mikrotik, nodos, olts

api_v1_router = APIRouter()

api_v1_router.include_router(auth.router)
api_v1_router.include_router(empresas.router)
api_v1_router.include_router(nodos.router)
api_v1_router.include_router(olts.router)
api_v1_router.include_router(mikrotik.router)
