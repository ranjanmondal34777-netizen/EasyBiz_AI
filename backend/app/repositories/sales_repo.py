from typing import List, Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.tenant_context import TenantContext
from app.models.branch import Branch
from app.models.catalog import Product
from app.models.sales import Sale, SaleItem


class SalesRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_branch(
        self, tenant: TenantContext, branch_id: uuid.UUID
    ) -> Optional[Branch]:
        stmt = select(Branch).where(
            Branch.id == branch_id,
            Branch.business_id == tenant.business_id,
            Branch.is_active.is_(True),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_default_branch(self, tenant: TenantContext) -> Optional[Branch]:
        stmt = (
            select(Branch)
            .where(
                Branch.business_id == tenant.business_id,
                Branch.is_active.is_(True),
            )
            .order_by(Branch.is_default.desc(), Branch.created_at.asc())
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def next_sale_number(self, tenant: TenantContext) -> str:
        count = (
            await self.db.execute(
                select(func.count(Sale.id)).where(
                    Sale.business_id == tenant.business_id
                )
            )
        ).scalar_one()
        return f"SAL-{int(count) + 1:05d}"

    async def list_sales(
        self, tenant: TenantContext, *, limit: int = 50
    ) -> List[Sale]:
        stmt = (
            select(Sale)
            .options(
                selectinload(Sale.customer),
                selectinload(Sale.items)
                .selectinload(SaleItem.product)
                .selectinload(Product.unit),
                selectinload(Sale.refunds),
            )
            .where(Sale.business_id == tenant.business_id)
            .order_by(Sale.created_at.desc())
            .limit(limit)
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_sale(
        self,
        tenant: TenantContext,
        sale_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Optional[Sale]:
        stmt = (
            select(Sale)
            .options(
                selectinload(Sale.customer),
                selectinload(Sale.items)
                .selectinload(SaleItem.product)
                .selectinload(Product.unit),
                selectinload(Sale.refunds),
            )
            .where(
                Sale.id == sale_id,
                Sale.business_id == tenant.business_id,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        stmt = stmt.execution_options(populate_existing=True)
        return (await self.db.execute(stmt)).scalar_one_or_none()
