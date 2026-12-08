from typing import List
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenant_context import TenantContext, get_current_user, get_tenant_context
from app.database.session import get_db
from app.models.user import User
from app.schemas.business import (
    BusinessCreateRequest,
    BusinessDetailResponse,
    BusinessSummaryResponse,
    BusinessUpdateRequest,
)
from app.services.business_service import BusinessService

router = APIRouter(prefix="/businesses", tags=["Businesses"])


@router.get("", response_model=List[BusinessSummaryResponse])
async def list_businesses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[BusinessSummaryResponse]:
    service = BusinessService(db)
    return await service.list_user_businesses(current_user.id)


@router.post(
    "",
    response_model=BusinessDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_business(
    payload: BusinessCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> BusinessDetailResponse:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    service = BusinessService(db)
    return await service.create_business(
        current_user.id,
        payload,
        request_id=request_id,
        ip_address=ip_address,
    )


@router.get("/{business_id}", response_model=BusinessDetailResponse)
async def get_business(
    business_id: uuid.UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> BusinessDetailResponse:
    service = BusinessService(db)
    return await service.get_business_detail(tenant, business_id)


@router.patch("/{business_id}", response_model=BusinessDetailResponse)
async def update_business(
    business_id: uuid.UUID,
    payload: BusinessUpdateRequest,
    request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> BusinessDetailResponse:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    service = BusinessService(db)
    return await service.update_business(
        tenant,
        business_id,
        payload,
        request_id=request_id,
        ip_address=ip_address,
    )
