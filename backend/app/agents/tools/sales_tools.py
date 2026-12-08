from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompts.system_prompts import sanitize_untrusted_text
from app.agents.tools.base import ToolSpec, all_roles
from app.core.tenant_context import TenantContext
from app.models.catalog import Product
from app.models.sales import Sale, SaleItem, SaleStatus

IST = ZoneInfo("Asia/Kolkata")


class SalesOverviewInput(BaseModel):
    days: int = Field(default=30, ge=1, le=365)


class TopProductsInput(BaseModel):
    days: int = Field(default=30, ge=1, le=365)
    limit: int = Field(default=10, ge=1, le=25)


async def get_sales_overview(
    tenant: TenantContext, db: AsyncSession, args: SalesOverviewInput
) -> Dict[str, Any]:
    now_utc = datetime.now(timezone.utc)
    since_utc = now_utc - timedelta(days=args.days)
    today_ist = now_utc.astimezone(IST).date()
    week_ago_ist = today_ist - timedelta(days=7)

    stmt = select(Sale).where(
        Sale.business_id == tenant.business_id,
        Sale.created_at >= since_utc,
    )
    sales = (await db.execute(stmt)).scalars().all()

    today_total = Decimal("0.00")
    today_count = 0
    week_total = Decimal("0.00")
    week_count = 0
    period_total = Decimal("0.00")
    completed_count = 0
    refunded_count = 0
    by_payment: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))

    for sale in sales:
        if sale.status == SaleStatus.REFUNDED:
            refunded_count += 1
            continue
        completed_count += 1
        period_total += sale.total_amount
        by_payment[sale.payment_method.value] += sale.total_amount
        sale_ist_date = sale.created_at.astimezone(IST).date()
        if sale_ist_date == today_ist:
            today_total += sale.total_amount
            today_count += 1
        if sale_ist_date >= week_ago_ist:
            week_total += sale.total_amount
            week_count += 1

    return {
        "window_days": args.days,
        "today_sales_inr": f"{today_total:.2f}",
        "today_orders": today_count,
        "last_7_days_sales_inr": f"{week_total:.2f}",
        "last_7_days_orders": week_count,
        "period_sales_inr": f"{period_total:.2f}",
        "completed_orders": completed_count,
        "refunded_orders": refunded_count,
        "by_payment_method_inr": {k: f"{v:.2f}" for k, v in by_payment.items()},
    }


async def get_top_selling_products(
    tenant: TenantContext, db: AsyncSession, args: TopProductsInput
) -> Dict[str, Any]:
    since_utc = datetime.now(timezone.utc) - timedelta(days=args.days)
    stmt = (
        select(
            Product.id,
            Product.sku,
            Product.name,
            func.coalesce(func.sum(SaleItem.quantity), Decimal("0.000")),
            func.coalesce(func.sum(SaleItem.line_total), Decimal("0.00")),
        )
        .join(SaleItem, SaleItem.product_id == Product.id)
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(
            Sale.business_id == tenant.business_id,
            Product.business_id == tenant.business_id,
            Sale.status == SaleStatus.COMPLETED,
            Sale.created_at >= since_utc,
        )
        .group_by(Product.id, Product.sku, Product.name)
        .order_by(func.sum(SaleItem.line_total).desc())
        .limit(args.limit)
    )
    rows = (await db.execute(stmt)).all()
    products = [
        {
            "product_id": str(pid),
            "sku": sanitize_untrusted_text(sku, 64),
            "name": sanitize_untrusted_text(name, 140),
            "quantity_sold": str(qty),
            "revenue_inr": f"{Decimal(rev):.2f}",
        }
        for pid, sku, name, qty, rev in rows
    ]
    return {"window_days": args.days, "top_products": products}


SALES_TOOLS = (
    ToolSpec(
        name="get_sales_overview",
        agent_slug="sales_agent",
        description="Get today's, last 7 days', and window-level POS sales totals and payment breakdown.",
        allowed_roles=all_roles(),
        input_schema=SalesOverviewInput,
        handler=get_sales_overview,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_top_selling_products",
        agent_slug="sales_agent",
        description="Get top-selling products ranked by revenue in INR.",
        allowed_roles=all_roles(),
        input_schema=TopProductsInput,
        handler=get_top_selling_products,  # type: ignore[arg-type]
    ),
)
