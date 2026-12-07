from fastapi import APIRouter

from app.api.v1 import auth, businesses, catalog, inventory, parties, sales

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth.router)
api_v1_router.include_router(businesses.router)
api_v1_router.include_router(catalog.router)
api_v1_router.include_router(inventory.router)
api_v1_router.include_router(parties.router)
api_v1_router.include_router(sales.router)
