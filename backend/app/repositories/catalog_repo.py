from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.tenant_context import TenantContext
from app.models.catalog import Category, Product, Unit
from app.models.inventory import StockBalance


class CatalogRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # --- Categories ---
    async def list_categories(self, tenant: TenantContext) -> List[Category]:
        stmt = (
            select(Category)
            .where(Category.business_id == tenant.business_id)
            .order_by(Category.name.asc())
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_category(
        self, tenant: TenantContext, category_id: uuid.UUID
    ) -> Optional[Category]:
        stmt = select(Category).where(
            Category.id == category_id,
            Category.business_id == tenant.business_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_category_by_name(
        self, tenant: TenantContext, name: str
    ) -> Optional[Category]:
        stmt = select(Category).where(
            Category.business_id == tenant.business_id,
            func.lower(Category.name) == name.strip().lower(),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_category(
        self, tenant: TenantContext, *, name: str, description: Optional[str]
    ) -> Category:
        category = Category(
            business_id=tenant.business_id,
            name=name.strip(),
            description=description.strip() if description else None,
        )
        self.db.add(category)
        await self.db.flush()
        return category

    # --- Units ---
    async def list_units(self, tenant: TenantContext) -> List[Unit]:
        stmt = (
            select(Unit)
            .where(Unit.business_id == tenant.business_id)
            .order_by(Unit.name.asc())
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_unit(
        self, tenant: TenantContext, unit_id: uuid.UUID
    ) -> Optional[Unit]:
        stmt = select(Unit).where(
            Unit.id == unit_id,
            Unit.business_id == tenant.business_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_unit_by_symbol(
        self, tenant: TenantContext, symbol: str
    ) -> Optional[Unit]:
        stmt = select(Unit).where(
            Unit.business_id == tenant.business_id,
            func.lower(Unit.symbol) == symbol.strip().lower(),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_unit(
        self, tenant: TenantContext, *, name: str, symbol: str
    ) -> Unit:
        unit = Unit(
            business_id=tenant.business_id,
            name=name.strip(),
            symbol=symbol.strip(),
        )
        self.db.add(unit)
        await self.db.flush()
        return unit

    # --- Products ---
    async def get_product(
        self, tenant: TenantContext, product_id: uuid.UUID
    ) -> Optional[Product]:
        stmt = (
            select(Product)
            .options(selectinload(Product.category), selectinload(Product.unit))
            .where(
                Product.id == product_id,
                Product.business_id == tenant.business_id,
            )
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_product_by_sku(
        self, tenant: TenantContext, sku: str
    ) -> Optional[Product]:
        stmt = select(Product).where(
            Product.business_id == tenant.business_id,
            func.lower(Product.sku) == sku.strip().lower(),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_products_with_stock(
        self,
        tenant: TenantContext,
        *,
        search: Optional[str] = None,
        low_stock_only: bool = False,
        expiring_soon_only: bool = False,
        expiry_window_days: int = 15,
        include_inactive: bool = False,
    ) -> List[Tuple[Product, Decimal]]:
        stock_subq = (
            select(
                StockBalance.product_id,
                func.coalesce(func.sum(StockBalance.quantity), Decimal("0.000")).label(
                    "total_stock"
                ),
            )
            .where(StockBalance.business_id == tenant.business_id)
            .group_by(StockBalance.product_id)
            .subquery()
        )

        total_stock_expr = func.coalesce(
            stock_subq.c.total_stock, Decimal("0.000")
        )

        stmt = (
            select(Product, total_stock_expr)
            .outerjoin(stock_subq, stock_subq.c.product_id == Product.id)
            .options(selectinload(Product.category), selectinload(Product.unit))
            .where(Product.business_id == tenant.business_id)
        )

        if not include_inactive:
            stmt = stmt.where(Product.is_active.is_(True))

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Product.name.ilike(pattern),
                    Product.sku.ilike(pattern),
                    Product.barcode.ilike(pattern),
                    Product.batch_number.ilike(pattern),
                )
            )

        if low_stock_only:
            stmt = stmt.where(total_stock_expr <= Product.reorder_level)

        if expiring_soon_only:
            today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
            cutoff = today_ist + timedelta(days=expiry_window_days)
            stmt = stmt.where(
                Product.expiry_date.is_not(None),
                Product.expiry_date <= cutoff,
            )

        stmt = stmt.order_by(Product.name.asc())
        rows = (await self.db.execute(stmt)).all()
        return [(row[0], Decimal(row[1])) for row in rows]

    async def get_product_total_stock(
        self, tenant: TenantContext, product_id: uuid.UUID
    ) -> Decimal:
        stmt = select(
            func.coalesce(func.sum(StockBalance.quantity), Decimal("0.000"))
        ).where(
            StockBalance.business_id == tenant.business_id,
            StockBalance.product_id == product_id,
        )
        val = (await self.db.execute(stmt)).scalar_one()
        return Decimal(val)
