from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, Optional
import uuid
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompts.system_prompts import sanitize_untrusted_text
from app.agents.tools.base import ToolSpec
from app.core.tenant_context import TenantContext
from app.models.catalog import Product
from app.models.inventory import StockMovement, Warehouse
from app.models.membership import MembershipRole
from app.repositories.catalog_repo import CatalogRepository

INVENTORY_ROLES = frozenset(
    {MembershipRole.OWNER, MembershipRole.MANAGER, MembershipRole.CASHIER}
)


class LowStockInput(BaseModel):
    search: Optional[str] = Field(default=None, max_length=100)
    limit: int = Field(default=25, ge=1, le=100)


class StockSummaryInput(BaseModel):
    warehouse_id: Optional[uuid.UUID] = None
    search: Optional[str] = Field(default=None, max_length=100)


class RecentMovementsInput(BaseModel):
    limit: int = Field(default=15, ge=1, le=50)


class ExpiringProductsInput(BaseModel):
    days_ahead: int = Field(default=15, ge=1, le=90)
    limit: int = Field(default=25, ge=1, le=100)


async def get_low_stock_products(
    tenant: TenantContext, db: AsyncSession, args: LowStockInput
) -> Dict[str, Any]:
    rows = await CatalogRepository(db).list_products_with_stock(
        tenant, search=args.search, low_stock_only=True
    )
    items = []
    for product, stock in rows[: args.limit]:
        gap = max(Decimal("0.000"), product.reorder_level - stock)
        items.append(
            {
                "product_id": str(product.id),
                "sku": sanitize_untrusted_text(product.sku, 64),
                "name": sanitize_untrusted_text(product.name, 140),
                "unit": product.unit.symbol,
                "current_stock": str(stock),
                "reorder_level": str(product.reorder_level),
                "reorder_gap": str(gap),
                "selling_price_inr": str(product.selling_price),
            }
        )
    return {
        "low_stock_count": len(rows),
        "returned_count": len(items),
        "items": items,
    }


async def get_stock_summary(
    tenant: TenantContext, db: AsyncSession, args: StockSummaryInput
) -> Dict[str, Any]:
    rows = await CatalogRepository(db).list_products_with_stock(
        tenant, search=args.search, low_stock_only=False
    )
    total_skus = len(rows)
    low_stock_count = 0
    out_of_stock_count = 0
    cost_valuation = Decimal("0.00")
    retail_valuation = Decimal("0.00")

    today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    expiring_soon_count = 0
    expired_count = 0

    for product, stock in rows:
        if stock <= product.reorder_level:
            low_stock_count += 1
        if stock <= Decimal("0.000"):
            out_of_stock_count += 1
        if product.expiry_date is not None:
            days = (product.expiry_date - today_ist).days
            if days < 0:
                expired_count += 1
            elif days <= 15:
                expiring_soon_count += 1
        cost_valuation += stock * product.cost_price
        retail_valuation += stock * product.selling_price

    return {
        "total_active_skus": total_skus,
        "low_stock_count": low_stock_count,
        "out_of_stock_count": out_of_stock_count,
        "expiring_soon_count": expiring_soon_count,
        "expired_count": expired_count,
        "cost_valuation_inr": f"{cost_valuation:.2f}",
        "retail_valuation_inr": f"{retail_valuation:.2f}",
    }


async def get_expiring_products(
    tenant: TenantContext, db: AsyncSession, args: ExpiringProductsInput
) -> Dict[str, Any]:
    rows = await CatalogRepository(db).list_products_with_stock(
        tenant, expiring_soon_only=True, expiry_window_days=args.days_ahead
    )
    today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    items = []
    for product, stock in rows[: args.limit]:
        assert product.expiry_date is not None
        days = (product.expiry_date - today_ist).days
        items.append(
            {
                "product_id": str(product.id),
                "sku": sanitize_untrusted_text(product.sku, 64),
                "name": sanitize_untrusted_text(product.name, 140),
                "batch_number": sanitize_untrusted_text(product.batch_number, 64),
                "expiry_date": product.expiry_date.isoformat(),
                "days_to_expiry": days,
                "status": "expired" if days < 0 else "expiring_soon",
                "current_stock": str(stock),
                "unit": product.unit.symbol,
                "selling_price_inr": str(product.selling_price),
                "cost_price_inr": str(product.cost_price),
            }
        )
    items.sort(key=lambda it: it["days_to_expiry"])
    return {
        "window_days": args.days_ahead,
        "expiring_count": len(items),
        "items": items,
    }


async def get_recent_stock_movements(
    tenant: TenantContext, db: AsyncSession, args: RecentMovementsInput
) -> Dict[str, Any]:
    stmt = (
        select(StockMovement, Product.name, Product.sku, Warehouse.name)
        .join(Product, StockMovement.product_id == Product.id)
        .join(Warehouse, StockMovement.warehouse_id == Warehouse.id)
        .where(
            StockMovement.business_id == tenant.business_id,
            Product.business_id == tenant.business_id,
        )
        .order_by(StockMovement.created_at.desc())
        .limit(args.limit)
    )
    rows = (await db.execute(stmt)).all()
    movements = [
        {
            "id": str(mv.id),
            "product_name": sanitize_untrusted_text(prod_name, 140),
            "sku": sanitize_untrusted_text(sku, 64),
            "warehouse": sanitize_untrusted_text(wh_name, 100),
            "movement_type": mv.movement_type.value,
            "quantity_delta": str(mv.quantity_delta),
            "notes": sanitize_untrusted_text(mv.notes, 200),
            "created_at": mv.created_at.isoformat(),
        }
        for mv, prod_name, sku, wh_name in rows
    ]
    return {"count": len(movements), "movements": movements}


INVENTORY_TOOLS = (
    ToolSpec(
        name="get_low_stock_products",
        agent_slug="inventory_agent",
        description="Get products at or below reorder level with reorder gap quantities.",
        allowed_roles=INVENTORY_ROLES,
        input_schema=LowStockInput,
        handler=get_low_stock_products,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_stock_summary",
        agent_slug="inventory_agent",
        description="Get overall SKU counts, low-stock/out-of-stock totals, and inventory valuation in INR.",
        allowed_roles=INVENTORY_ROLES,
        input_schema=StockSummaryInput,
        handler=get_stock_summary,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_recent_stock_movements",
        agent_slug="inventory_agent",
        description="Get recent stock movements (opening_stock, purchase_in, sale_out, return_in, adjustment).",
        allowed_roles=INVENTORY_ROLES,
        input_schema=RecentMovementsInput,
        handler=get_recent_stock_movements,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_expiring_products",
        agent_slug="inventory_agent",
        description="Get expired products and products expiring within the next 15 days for clearance discounting or write-off.",
        allowed_roles=INVENTORY_ROLES,
        input_schema=ExpiringProductsInput,
        handler=get_expiring_products,  # type: ignore[arg-type]
    ),
)
