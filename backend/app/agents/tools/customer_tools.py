from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompts.system_prompts import sanitize_untrusted_text
from app.agents.tools.base import ToolSpec, all_roles
from app.core.tenant_context import TenantContext
from app.models.parties import Customer
from app.models.sales import Sale, SaleStatus
from app.services.parties_service import PartiesService


class InactiveCustomersInput(BaseModel):
    inactive_days: int = Field(default=30, ge=1, le=365)
    limit: int = Field(default=25, ge=1, le=100)


class CustomerProfileInput(BaseModel):
    customer_id: uuid.UUID


async def get_inactive_customers(
    tenant: TenantContext, db: AsyncSession, args: InactiveCustomersInput
) -> Dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.inactive_days)

    sales_agg = (
        select(
            Sale.customer_id,
            func.max(Sale.created_at).label("last_sale_at"),
            func.count(Sale.id).label("order_count"),
            func.coalesce(func.sum(Sale.total_amount), Decimal("0.00")).label(
                "total_spent"
            ),
        )
        .where(
            Sale.business_id == tenant.business_id,
            Sale.status == SaleStatus.COMPLETED,
            Sale.customer_id.is_not(None),
        )
        .group_by(Sale.customer_id)
        .subquery()
    )

    stmt = (
        select(
            Customer,
            sales_agg.c.last_sale_at,
            func.coalesce(sales_agg.c.order_count, 0),
            func.coalesce(sales_agg.c.total_spent, Decimal("0.00")),
        )
        .outerjoin(sales_agg, sales_agg.c.customer_id == Customer.id)
        .where(Customer.business_id == tenant.business_id)
        .where(
            (sales_agg.c.last_sale_at.is_(None))
            | (sales_agg.c.last_sale_at < cutoff)
        )
        .order_by(sales_agg.c.last_sale_at.asc().nulls_first())
        .limit(args.limit)
    )

    rows = (await db.execute(stmt)).all()
    inactive = [
        {
            "customer_id": str(cust.id),
            "name": sanitize_untrusted_text(cust.name, 120),
            "phone": sanitize_untrusted_text(cust.phone, 24),
            "last_purchase_at": last_dt.isoformat() if last_dt else None,
            "lifetime_orders": int(orders),
            "lifetime_spent_inr": f"{Decimal(spent):.2f}",
        }
        for cust, last_dt, orders, spent in rows
    ]
    return {
        "inactive_days_threshold": args.inactive_days,
        "inactive_count": len(inactive),
        "customers": inactive,
    }


async def get_customer_purchase_profile(
    tenant: TenantContext, db: AsyncSession, args: CustomerProfileInput
) -> Dict[str, Any]:
    detail = await PartiesService(db).get_customer_detail(tenant, args.customer_id)
    return {
        "customer_id": str(detail.id),
        "name": sanitize_untrusted_text(detail.name, 120),
        "phone": sanitize_untrusted_text(detail.phone, 24),
        "total_orders": detail.purchase_summary.total_orders,
        "completed_orders": detail.purchase_summary.completed_orders,
        "total_spent_inr": str(detail.purchase_summary.total_spent),
        "last_purchase_at": detail.purchase_summary.last_purchase_at.isoformat()
        if detail.purchase_summary.last_purchase_at
        else None,
    }


CUSTOMER_TOOLS = (
    ToolSpec(
        name="get_inactive_customers",
        agent_slug="customer_agent",
        description="Find customers who have not purchased within the configured inactivity days.",
        allowed_roles=all_roles(),
        input_schema=InactiveCustomersInput,
        handler=get_inactive_customers,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_customer_purchase_profile",
        agent_slug="customer_agent",
        description="Get a customer's lifetime orders, spend in INR, and recent sales.",
        allowed_roles=all_roles(),
        input_schema=CustomerProfileInput,
        handler=get_customer_purchase_profile,  # type: ignore[arg-type]
    ),
)
