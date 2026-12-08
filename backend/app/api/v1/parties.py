from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.membership import MembershipRole
from app.schemas.parties import (
    CustomerCreate,
    CustomerDetailResponse,
    CustomerPaymentCreate,
    CustomerResponse,
    CustomerUpdate,
    SupplierCreate,
    SupplierResponse,
    SupplierUpdate,
)
from app.services.parties_service import PartiesService

router = APIRouter(tags=["Customers & Suppliers"])


@router.get("/customers", response_model=List[CustomerResponse])
async def list_customers(
    search: Optional[str] = Query(default=None),
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[CustomerResponse]:
    return await PartiesService(db).list_customers(tenant, search=search)


@router.post(
    "/customers",
    response_model=CustomerDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_customer(
    payload: CustomerCreate,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> CustomerDetailResponse:
    return await PartiesService(db).create_customer(tenant, payload)


@router.get("/customers/{customer_id}", response_model=CustomerDetailResponse)
async def get_customer(
    customer_id: uuid.UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> CustomerDetailResponse:
    return await PartiesService(db).get_customer_detail(tenant, customer_id)


@router.patch("/customers/{customer_id}", response_model=CustomerDetailResponse)
async def update_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> CustomerDetailResponse:
    return await PartiesService(db).update_customer(tenant, customer_id, payload)


@router.post(
    "/customers/{customer_id}/payments",
    response_model=CustomerDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_customer_payment(
    customer_id: uuid.UUID,
    payload: CustomerPaymentCreate,
    request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> CustomerDetailResponse:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return await PartiesService(db).record_customer_payment(
        tenant,
        customer_id,
        payload,
        request_id=request_id,
        ip_address=ip_address,
    )


@router.get("/suppliers", response_model=List[SupplierResponse])
async def list_suppliers(
    search: Optional[str] = Query(default=None),
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> List[SupplierResponse]:
    return await PartiesService(db).list_suppliers(tenant, search=search)


@router.post(
    "/suppliers",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_supplier(
    payload: SupplierCreate,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> SupplierResponse:
    return await PartiesService(db).create_supplier(tenant, payload)


@router.get("/suppliers/{supplier_id}", response_model=SupplierResponse)
async def get_supplier(
    supplier_id: uuid.UUID,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> SupplierResponse:
    service = PartiesService(db)
    supplier = await service.parties.get_supplier(tenant, supplier_id)
    if supplier is None:
        raise NotFoundError("Supplier not found")
    return SupplierResponse.model_validate(supplier)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierResponse)
async def update_supplier(
    supplier_id: uuid.UUID,
    payload: SupplierUpdate,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> SupplierResponse:
    return await PartiesService(db).update_supplier(tenant, supplier_id, payload)
