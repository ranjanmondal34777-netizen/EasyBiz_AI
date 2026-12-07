from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.tenant_context import TenantContext
from app.models.parties import Customer, CustomerAddress, Supplier
from app.models.sales import Sale, SaleStatus


class PartiesRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # --- Customers ---
    async def list_customers(
        self, tenant: TenantContext, *, search: Optional[str] = None
    ) -> List[Customer]:
        stmt = select(Customer).where(Customer.business_id == tenant.business_id)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Customer.name.ilike(pattern),
                    Customer.phone.ilike(pattern),
                    Customer.email.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Customer.name.asc())
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_customer(
        self, tenant: TenantContext, customer_id: uuid.UUID
    ) -> Optional[Customer]:
        stmt = (
            select(Customer)
            .options(selectinload(Customer.addresses))
            .where(
                Customer.id == customer_id,
                Customer.business_id == tenant.business_id,
            )
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_customer_sales_summary(
        self, tenant: TenantContext, customer_id: uuid.UUID
    ) -> tuple[int, int, Decimal, Optional[object]]:
        total_orders = (
            await self.db.execute(
                select(func.count(Sale.id)).where(
                    Sale.business_id == tenant.business_id,
                    Sale.customer_id == customer_id,
                )
            )
        ).scalar_one()

        completed_row = (
            await self.db.execute(
                select(
                    func.count(Sale.id),
                    func.coalesce(func.sum(Sale.total_amount), Decimal("0.00")),
                    func.max(Sale.created_at),
                ).where(
                    Sale.business_id == tenant.business_id,
                    Sale.customer_id == customer_id,
                    Sale.status == SaleStatus.COMPLETED,
                )
            )
        ).one()

        return (
            int(total_orders),
            int(completed_row[0]),
            Decimal(completed_row[1]),
            completed_row[2],
        )

    async def list_customer_recent_sales(
        self, tenant: TenantContext, customer_id: uuid.UUID, limit: int = 10
    ) -> List[Sale]:
        stmt = (
            select(Sale)
            .where(
                Sale.business_id == tenant.business_id,
                Sale.customer_id == customer_id,
            )
            .order_by(Sale.created_at.desc())
            .limit(limit)
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def create_customer(
        self,
        tenant: TenantContext,
        *,
        name: str,
        phone: Optional[str],
        email: Optional[str],
        gstin: Optional[str],
        notes: Optional[str],
        addresses: list[dict],
    ) -> Customer:
        customer = Customer(
            business_id=tenant.business_id,
            name=name.strip(),
            phone=phone.strip() if phone else None,
            email=email.strip().lower() if email else None,
            gstin=gstin,
            notes=notes.strip() if notes else None,
        )
        self.db.add(customer)
        await self.db.flush()

        for addr in addresses:
            self.db.add(
                CustomerAddress(
                    business_id=tenant.business_id,
                    customer_id=customer.id,
                    label=addr["label"].strip(),
                    line1=addr["line1"].strip(),
                    city=addr.get("city"),
                    state=addr.get("state"),
                    postal_code=addr.get("postal_code"),
                )
            )
        await self.db.flush()
        return customer

    # --- Suppliers ---
    async def list_suppliers(
        self, tenant: TenantContext, *, search: Optional[str] = None
    ) -> List[Supplier]:
        stmt = select(Supplier).where(Supplier.business_id == tenant.business_id)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Supplier.name.ilike(pattern),
                    Supplier.contact_person.ilike(pattern),
                    Supplier.phone.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Supplier.name.asc())
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_supplier(
        self, tenant: TenantContext, supplier_id: uuid.UUID
    ) -> Optional[Supplier]:
        stmt = select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.business_id == tenant.business_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_supplier(
        self,
        tenant: TenantContext,
        *,
        name: str,
        contact_person: Optional[str],
        phone: Optional[str],
        email: Optional[str],
        gstin: Optional[str],
        address: Optional[str],
    ) -> Supplier:
        supplier = Supplier(
            business_id=tenant.business_id,
            name=name.strip(),
            contact_person=contact_person.strip() if contact_person else None,
            phone=phone.strip() if phone else None,
            email=email.strip().lower() if email else None,
            gstin=gstin,
            address=address.strip() if address else None,
        )
        self.db.add(supplier)
        await self.db.flush()
        return supplier
