from fastapi import APIRouter

from app.api.v1 import auth, empresas, nodos

api_v1_router = APIRouter()

api_v1_router.include_router(auth.router)
api_v1_router.include_router(empresas.router)
api_v1_router.include_router(nodos.router)
# Los routers de olts y mikrotik se agregarán en los Pasos 5 y 6
