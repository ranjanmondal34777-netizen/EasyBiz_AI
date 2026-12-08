from typing import List
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.membership import MembershipRole
from app.schemas.sales import (
    RefundCreate,
    SaleCreate,
    SaleResponse,
    SaleReturnCreate,
    SaleReturnResponse,
)
from app.services.sales_service import SalesService

router = APIRouter(prefix="/sales", tags=["Sales"])


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.post(
    "",
    response_model=SaleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_sale(
    payload: SaleCreate,
    request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> SaleResponse:
    request_id, ip_address = _request_meta(request)
    return await SalesService(db).create_sale(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )


@router.get("", response_model=List[SaleResponse])
async def list_sales(
    limit: int = Query(default=50, ge=1, le=200),
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[SaleResponse]:
    return await SalesService(db).list_sales(tenant, limit=limit)


@router.get("/{sale_id}", response_model=SaleResponse)
async def get_sale(
    sale_id: uuid.UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> SaleResponse:
    return await SalesService(db).get_sale(tenant, sale_id)


@router.post("/{sale_id}/refund", response_model=SaleResponse)
async def refund_sale(
    sale_id: uuid.UUID,
    payload: RefundCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> SaleResponse:
    request_id, ip_address = _request_meta(request)
    return await SalesService(db).refund_sale(
        tenant, sale_id, payload, request_id=request_id, ip_address=ip_address
    )


@router.post(
    "/{sale_id}/return",
    response_model=SaleReturnResponse,
    status_code=status.HTTP_201_CREATED,
)
async def return_sale_items(
    sale_id: uuid.UUID,
    payload: SaleReturnCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> SaleReturnResponse:
    request_id, ip_address = _request_meta(request)
    return await SalesService(db).process_return(
        tenant, sale_id, payload, request_id=request_id, ip_address=ip_address
    )
