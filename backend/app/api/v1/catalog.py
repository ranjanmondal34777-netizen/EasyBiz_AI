from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.membership import MembershipRole
from app.schemas.catalog import (
    CategoryCreate,
    CategoryResponse,
    UnitCreate,
    UnitResponse,
)
from app.services.catalog_service import CatalogService

router = APIRouter(tags=["Catalog"])


@router.get("/categories", response_model=List[CategoryResponse])
async def list_categories(
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[CategoryResponse]:
    return await CatalogService(db).list_categories(tenant)


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    payload: CategoryCreate,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> CategoryResponse:
    return await CatalogService(db).create_category(tenant, payload)


@router.get("/units", response_model=List[UnitResponse])
async def list_units(
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[UnitResponse]:
    return await CatalogService(db).list_units(tenant)


@router.post(
    "/units",
    response_model=UnitResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_unit(
    payload: UnitCreate,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> UnitResponse:
    return await CatalogService(db).create_unit(tenant, payload)
