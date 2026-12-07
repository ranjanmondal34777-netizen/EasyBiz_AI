from typing import List, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.tenant_context import TenantContext
from app.repositories.parties_repo import PartiesRepository
from app.schemas.parties import (
    CustomerAddressResponse,
    CustomerCreate,
    CustomerDetailResponse,
    CustomerPurchaseSummary,
    CustomerResponse,
    CustomerSaleHistoryItem,
    CustomerUpdate,
    SupplierCreate,
    SupplierResponse,
    SupplierUpdate,
)


class PartiesService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.parties = PartiesRepository(db)

    # --- Customers ---
    async def list_customers(
        self, tenant: TenantContext, *, search: Optional[str] = None
    ) -> List[CustomerResponse]:
        rows = await self.parties.list_customers(tenant, search=search)
        return [CustomerResponse.model_validate(c) for c in rows]

    async def create_customer(
        self, tenant: TenantContext, payload: CustomerCreate
    ) -> CustomerDetailResponse:
        customer = await self.parties.create_customer(
            tenant,
            name=payload.name,
            phone=payload.phone,
            email=str(payload.email) if payload.email else None,
            gstin=payload.gstin,
            notes=payload.notes,
            addresses=[a.model_dump() for a in payload.addresses],
        )
        await self.db.commit()
        return await self.get_customer_detail(tenant, customer.id)

    async def get_customer_detail(
        self, tenant: TenantContext, customer_id: uuid.UUID
    ) -> CustomerDetailResponse:
        customer = await self.parties.get_customer(tenant, customer_id)
        if customer is None:
            raise NotFoundError("Customer not found")

        (
            total_orders,
            completed_orders,
            total_spent,
            last_purchase_at,
        ) = await self.parties.get_customer_sales_summary(tenant, customer_id)
        recent = await self.parties.list_customer_recent_sales(tenant, customer_id)

        return CustomerDetailResponse(
            id=customer.id,
            business_id=customer.business_id,
            name=customer.name,
            phone=customer.phone,
            email=customer.email,
            gstin=customer.gstin,
            notes=customer.notes,
            created_at=customer.created_at,
            addresses=[
                CustomerAddressResponse.model_validate(a)
                for a in customer.addresses
            ],
            purchase_summary=CustomerPurchaseSummary(
                total_orders=total_orders,
                completed_orders=completed_orders,
                total_spent=total_spent,
                last_purchase_at=last_purchase_at,
            ),
            recent_sales=[
                CustomerSaleHistoryItem(
                    id=s.id,
                    sale_number=s.sale_number,
                    status=s.status.value,
                    total_amount=s.total_amount,
                    payment_method=s.payment_method.value,
                    created_at=s.created_at,
                )
                for s in recent
            ],
        )

    async def update_customer(
        self,
        tenant: TenantContext,
        customer_id: uuid.UUID,
        payload: CustomerUpdate,
    ) -> CustomerDetailResponse:
        customer = await self.parties.get_customer(tenant, customer_id)
        if customer is None:
            raise NotFoundError("Customer not found")

        data = payload.model_dump(exclude_unset=True)
        for field in ("name", "phone", "email", "gstin", "notes"):
            if field in data:
                val = data[field]
                if isinstance(val, str):
                    val = val.strip()
                    if field == "email":
                        val = val.lower()
                setattr(customer, field, val)

        await self.db.commit()
        return await self.get_customer_detail(tenant, customer.id)

    # --- Suppliers ---
    async def list_suppliers(
        self, tenant: TenantContext, *, search: Optional[str] = None
    ) -> List[SupplierResponse]:
        rows = await self.parties.list_suppliers(tenant, search=search)
        return [SupplierResponse.model_validate(s) for s in rows]

    async def create_supplier(
        self, tenant: TenantContext, payload: SupplierCreate
    ) -> SupplierResponse:
        supplier = await self.parties.create_supplier(
            tenant,
            name=payload.name,
            contact_person=payload.contact_person,
            phone=payload.phone,
            email=str(payload.email) if payload.email else None,
            gstin=payload.gstin,
            address=payload.address,
        )
        await self.db.commit()
        await self.db.refresh(supplier)
        return SupplierResponse.model_validate(supplier)

    async def update_supplier(
        self,
        tenant: TenantContext,
        supplier_id: uuid.UUID,
        payload: SupplierUpdate,
    ) -> SupplierResponse:
        supplier = await self.parties.get_supplier(tenant, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found")

        data = payload.model_dump(exclude_unset=True)
        for field in ("name", "contact_person", "phone", "email", "gstin", "address"):
            if field in data:
                val = data[field]
                if isinstance(val, str):
                    val = val.strip()
                    if field == "email":
                        val = val.lower()
                setattr(supplier, field, val)

        await self.db.commit()
        await self.db.refresh(supplier)
        return SupplierResponse.model_validate(supplier)
