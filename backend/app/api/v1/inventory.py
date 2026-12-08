from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.membership import MembershipRole
from app.schemas.catalog import ProductCreate, ProductResponse, ProductUpdate
from app.schemas.inventory import (
    StockBalanceResponse,
    StockMovementCreate,
    StockMovementResponse,
    StockWriteOffCreate,
    StockWriteOffResponse,
    WarehouseResponse,
)
from app.services.catalog_service import CatalogService
from app.services.inventory_service import InventoryService

router = APIRouter(prefix="/inventory", tags=["Inventory"])


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.get("/products", response_model=List[ProductResponse])
async def list_products(
    search: Optional[str] = Query(default=None, description="Search by name, SKU, or barcode"),
    low_stock: bool = Query(default=False, description="Filter products where stock <= reorder_level"),
    expiring_soon: bool = Query(default=False, description="Filter products expiring within 15 days or expired"),
    include_inactive: bool = Query(default=False),
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[ProductResponse]:
    return await CatalogService(db).list_products(
        tenant,
        search=search,
        low_stock_only=low_stock,
        expiring_soon_only=expiring_soon,
        include_inactive=include_inactive,
    )


@router.post(
    "/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    payload: ProductCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    request_id, ip_address = _request_meta(request)
    return await CatalogService(db).create_product(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )


@router.patch("/products/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    return await CatalogService(db).update_product(tenant, product_id, payload)


@router.delete(
    "/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_product(
    product_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    request_id, ip_address = _request_meta(request)
    await CatalogService(db).deactivate_product(
        tenant, product_id, request_id=request_id, ip_address=ip_address
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/warehouses", response_model=List[WarehouseResponse])
async def list_warehouses(
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[WarehouseResponse]:
    return await InventoryService(db).list_warehouses(tenant)


@router.get("/stock", response_model=List[StockBalanceResponse])
async def list_stock(
    warehouse_id: Optional[uuid.UUID] = Query(default=None),
    low_stock: bool = Query(default=False),
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[StockBalanceResponse]:
    return await InventoryService(db).list_stock(
        tenant, warehouse_id=warehouse_id, low_stock_only=low_stock
    )


@router.post(
    "/movements",
    response_model=StockMovementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_stock_movement(
    payload: StockMovementCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StockMovementResponse:
    request_id, ip_address = _request_meta(request)
    return await InventoryService(db).record_movement(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )


@router.post(
    "/write-off",
    response_model=StockWriteOffResponse,
    status_code=status.HTTP_201_CREATED,
)
async def write_off_stock(
    payload: StockWriteOffCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> StockWriteOffResponse:
    request_id, ip_address = _request_meta(request)
    return await InventoryService(db).write_off_stock(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )
