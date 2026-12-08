from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.tools.base import ToolSpec
from app.core.tenant_context import TenantContext
from app.models.catalog import Product
from app.models.finance import Expense
from app.models.membership import MembershipRole
from app.models.sales import Sale, SaleItem, SaleStatus
from app.repositories.catalog_repo import CatalogRepository
from app.services.tax_service import q2

BI_ROLES = frozenset(
    {MembershipRole.OWNER, MembershipRole.MANAGER, MembershipRole.ACCOUNTANT}
)


class PeriodComparisonInput(BaseModel):
    days: int = Field(default=7, ge=1, le=90)


class ProfitDriversInput(BaseModel):
    days: int = Field(default=30, ge=1, le=180)


async def _window_metrics(
    tenant: TenantContext,
    db: AsyncSession,
    start_utc: datetime,
    end_utc: datetime,
) -> Dict[str, Any]:
    sales_row = (
        await db.execute(
            select(
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.total_amount), Decimal("0.00")),
                func.coalesce(func.sum(Sale.discount_amount), Decimal("0.00")),
            ).where(
                Sale.business_id == tenant.business_id,
                Sale.status == SaleStatus.COMPLETED,
                Sale.created_at >= start_utc,
                Sale.created_at < end_utc,
            )
        )
    ).one()

    refund_count = (
        await db.execute(
            select(func.count(Sale.id)).where(
                Sale.business_id == tenant.business_id,
                Sale.status == SaleStatus.REFUNDED,
                Sale.created_at >= start_utc,
                Sale.created_at < end_utc,
            )
        )
    ).scalar_one()

    cogs_val = (
        await db.execute(
            select(
                func.coalesce(
                    func.sum(SaleItem.quantity * Product.cost_price), Decimal("0.00")
                )
            )
            .join(Sale, SaleItem.sale_id == Sale.id)
            .join(Product, SaleItem.product_id == Product.id)
            .where(
                Sale.business_id == tenant.business_id,
                Sale.status == SaleStatus.COMPLETED,
                Sale.created_at >= start_utc,
                Sale.created_at < end_utc,
            )
        )
    ).scalar_one()

    exp_val = (
        await db.execute(
            select(func.coalesce(func.sum(Expense.amount), Decimal("0.00"))).where(
                Expense.business_id == tenant.business_id,
                Expense.expense_date >= start_utc.date(),
                Expense.expense_date <= end_utc.date(),
            )
        )
    ).scalar_one()

    rev = q2(Decimal(sales_row[1]))
    discounts = q2(Decimal(sales_row[2]))
    cogs = q2(Decimal(cogs_val))
    expenses = q2(Decimal(exp_val))
    gross_margin = q2(rev - cogs)
    net_operating = q2(gross_margin - expenses)

    return {
        "orders": int(sales_row[0]),
        "refunds": int(refund_count),
        "sales_inr": str(rev),
        "discounts_inr": str(discounts),
        "estimated_cogs_inr": str(cogs),
        "gross_margin_inr": str(gross_margin),
        "expenses_inr": str(expenses),
        "net_operating_inr": str(net_operating),
    }


async def compare_period_performance(
    tenant: TenantContext, db: AsyncSession, args: PeriodComparisonInput
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    curr_start = now - timedelta(days=args.days)
    prev_start = curr_start - timedelta(days=args.days)

    current = await _window_metrics(tenant, db, curr_start, now)
    prior = await _window_metrics(tenant, db, prev_start, curr_start)

    sales_delta = q2(Decimal(current["sales_inr"]) - Decimal(prior["sales_inr"]))
    exp_delta = q2(Decimal(current["expenses_inr"]) - Decimal(prior["expenses_inr"]))
    margin_delta = q2(
        Decimal(current["gross_margin_inr"]) - Decimal(prior["gross_margin_inr"])
    )

    return {
        "window_days": args.days,
        "current_period": current,
        "prior_period": prior,
        "deltas": {
            "sales_delta_inr": str(sales_delta),
            "expenses_delta_inr": str(exp_delta),
            "gross_margin_delta_inr": str(margin_delta),
        },
    }


async def analyze_profit_drivers(
    tenant: TenantContext, db: AsyncSession, args: ProfitDriversInput
) -> Dict[str, Any]:
    comp = await compare_period_performance(
        tenant, db, PeriodComparisonInput(days=args.days)
    )
    stock_rows = await CatalogRepository(db).list_products_with_stock(tenant)
    out_of_stock = [p.name for p, qty in stock_rows if qty <= Decimal("0.000")]
    low_stock = [p.name for p, qty in stock_rows if qty <= p.reorder_level]

    curr = comp["current_period"]
    prior = comp["prior_period"]
    drivers = []
    if Decimal(curr["sales_inr"]) < Decimal(prior["sales_inr"]):
        drivers.append("Measured fact: Sales revenue declined vs the prior period.")
    if Decimal(curr["expenses_inr"]) > Decimal(prior["expenses_inr"]):
        drivers.append("Measured fact: Operating expenses increased vs the prior period.")
    if Decimal(curr["discounts_inr"]) > Decimal(prior["discounts_inr"]):
        drivers.append("Measured fact: Customer discounts increased vs the prior period.")
    if int(curr["refunds"]) > int(prior["refunds"]):
        drivers.append("Measured fact: Sale refunds increased vs the prior period.")
    if out_of_stock:
        drivers.append(
            f"Hypothesis / Operational factor: {len(out_of_stock)} SKU(s) are currently out of stock, which may be limiting revenue."
        )

    return {
        "comparison": comp,
        "inventory_pressure": {
            "out_of_stock_count": len(out_of_stock),
            "low_stock_count": len(low_stock),
            "out_of_stock_skus": out_of_stock[:10],
        },
        "drivers_and_hypotheses": drivers,
    }


BI_TOOLS = (
    ToolSpec(
        name="compare_period_performance",
        agent_slug="bi_agent",
        description="Compare current vs prior period sales, expenses, and gross margin in INR.",
        allowed_roles=BI_ROLES,
        input_schema=PeriodComparisonInput,
        handler=compare_period_performance,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="analyze_profit_drivers",
        agent_slug="bi_agent",
        description="Correlate revenue, expense spikes, discounts, refunds, and stock-outs.",
        allowed_roles=BI_ROLES,
        input_schema=ProfitDriversInput,
        handler=analyze_profit_drivers,  # type: ignore[arg-type]
    ),
)
