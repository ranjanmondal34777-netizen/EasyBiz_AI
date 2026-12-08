from fastapi import APIRouter

from app.api.v1 import (
    ai,
    approvals,
    auth,
    billing,
    businesses,
    catalog,
    finance,
    inventory,
    parties,
    procurement,
    sales,
)

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth.router)
api_v1_router.include_router(businesses.router)
api_v1_router.include_router(catalog.router)
api_v1_router.include_router(inventory.router)
api_v1_router.include_router(parties.router)
api_v1_router.include_router(sales.router)
api_v1_router.include_router(billing.router)
api_v1_router.include_router(finance.router)
api_v1_router.include_router(ai.router)
api_v1_router.include_router(approvals.router)
api_v1_router.include_router(procurement.router)
