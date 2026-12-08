from typing import List
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.membership import MembershipRole
from app.schemas.procurement import (
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    SupplierProductCreate,
    SupplierProductResponse,
)
from app.services.procurement_service import ProcurementService

router = APIRouter(tags=["Procurement & Purchase Orders"])


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.get("/purchase-orders", response_model=List[PurchaseOrderResponse])
async def list_purchase_orders(
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> List[PurchaseOrderResponse]:
    return await ProcurementService(db).list_purchase_orders(tenant)


@router.post(
    "/purchase-orders",
    response_model=PurchaseOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_purchase_order(
    payload: PurchaseOrderCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderResponse:
    request_id, ip_address = _request_meta(request)
    return await ProcurementService(db).create_purchase_order(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )


@router.post(
    "/purchase-orders/{po_id}/receive",
    response_model=PurchaseOrderResponse,
)
async def receive_purchase_order(
    po_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> PurchaseOrderResponse:
    request_id, ip_address = _request_meta(request)
    return await ProcurementService(db).receive_purchase_order(
        tenant, po_id, request_id=request_id, ip_address=ip_address
    )


@router.get(
    "/suppliers/{supplier_id}/products",
    response_model=List[SupplierProductResponse],
)
async def list_supplier_products(
    supplier_id: uuid.UUID,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> List[SupplierProductResponse]:
    return await ProcurementService(db).list_supplier_products(tenant, supplier_id)


@router.post(
    "/suppliers/{supplier_id}/products",
    response_model=SupplierProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def link_supplier_product(
    supplier_id: uuid.UUID,
    payload: SupplierProductCreate,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> SupplierProductResponse:
    return await ProcurementService(db).upsert_supplier_product(
        tenant, supplier_id, payload
    )
