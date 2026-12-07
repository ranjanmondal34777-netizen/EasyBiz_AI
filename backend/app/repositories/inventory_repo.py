from decimal import Decimal
from typing import List, Optional, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenant_context import TenantContext
from app.models.catalog import Product, Unit
from app.models.inventory import (
    MovementType,
    StockBalance,
    StockMovement,
    Warehouse,
)


class InventoryRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_warehouses(self, tenant: TenantContext) -> List[Warehouse]:
        stmt = (
            select(Warehouse)
            .where(
                Warehouse.business_id == tenant.business_id,
                Warehouse.is_active.is_(True),
            )
            .order_by(Warehouse.is_default.desc(), Warehouse.name.asc())
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_warehouse(
        self, tenant: TenantContext, warehouse_id: uuid.UUID
    ) -> Optional[Warehouse]:
        stmt = select(Warehouse).where(
            Warehouse.id == warehouse_id,
            Warehouse.business_id == tenant.business_id,
            Warehouse.is_active.is_(True),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_default_warehouse(
        self, tenant: TenantContext
    ) -> Optional[Warehouse]:
        stmt = (
            select(Warehouse)
            .where(
                Warehouse.business_id == tenant.business_id,
                Warehouse.is_active.is_(True),
            )
            .order_by(Warehouse.is_default.desc(), Warehouse.created_at.asc())
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def list_stock_balances(
        self,
        tenant: TenantContext,
        *,
        warehouse_id: Optional[uuid.UUID] = None,
        low_stock_only: bool = False,
    ) -> List[Tuple[StockBalance, Product, Unit, Warehouse]]:
        stmt = (
            select(StockBalance, Product, Unit, Warehouse)
            .join(Product, StockBalance.product_id == Product.id)
            .join(Unit, Product.unit_id == Unit.id)
            .join(Warehouse, StockBalance.warehouse_id == Warehouse.id)
            .where(
                StockBalance.business_id == tenant.business_id,
                Product.business_id == tenant.business_id,
                Product.is_active.is_(True),
            )
        )
        if warehouse_id is not None:
            stmt = stmt.where(StockBalance.warehouse_id == warehouse_id)
        if low_stock_only:
            stmt = stmt.where(StockBalance.quantity <= Product.reorder_level)

        stmt = stmt.order_by(Product.name.asc(), Warehouse.name.asc())
        rows = (await self.db.execute(stmt)).all()
        return [(r[0], r[1], r[2], r[3]) for r in rows]

    async def get_or_create_balance_for_update(
        self,
        tenant: TenantContext,
        *,
        product_id: uuid.UUID,
        warehouse_id: uuid.UUID,
    ) -> StockBalance:
        """Fetch StockBalance with SELECT ... FOR UPDATE; create zero row if absent."""
        stmt = (
            select(StockBalance)
            .where(
                StockBalance.business_id == tenant.business_id,
                StockBalance.product_id == product_id,
                StockBalance.warehouse_id == warehouse_id,
            )
            .with_for_update()
        )
        balance = (await self.db.execute(stmt)).scalar_one_or_none()
        if balance is not None:
            return balance

        balance = StockBalance(
            business_id=tenant.business_id,
            product_id=product_id,
            warehouse_id=warehouse_id,
            quantity=Decimal("0.000"),
        )
        self.db.add(balance)
        await self.db.flush()

        # Re-select with FOR UPDATE so concurrent callers observe the locked row
        locked = (await self.db.execute(stmt)).scalar_one()
        return locked

    async def get_balance_for_update(
        self,
        tenant: TenantContext,
        *,
        product_id: uuid.UUID,
        warehouse_id: uuid.UUID,
    ) -> Optional[StockBalance]:
        stmt = (
            select(StockBalance)
            .where(
                StockBalance.business_id == tenant.business_id,
                StockBalance.product_id == product_id,
                StockBalance.warehouse_id == warehouse_id,
            )
            .with_for_update()
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def record_movement(
        self,
        tenant: TenantContext,
        *,
        product_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        movement_type: MovementType,
        quantity_delta: Decimal,
        reference_type: Optional[str] = None,
        reference_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> StockMovement:
        movement = StockMovement(
            business_id=tenant.business_id,
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity_delta=quantity_delta,
            reference_type=reference_type,
            reference_id=reference_id,
            notes=notes,
            created_by=tenant.user_id,
        )
        self.db.add(movement)
        await self.db.flush()
        return movement
