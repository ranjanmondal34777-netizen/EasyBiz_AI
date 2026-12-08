from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.prompts.system_prompts import sanitize_untrusted_text
from app.agents.tools.base import ToolSpec
from app.core.tenant_context import TenantContext
from app.models.membership import MembershipRole
from app.models.parties import Supplier
from app.models.procurement import SupplierProduct, SupplierQuotation
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.inventory_repo import InventoryRepository
from app.services.tax_service import q2

SUPPLIER_ROLES = frozenset({MembershipRole.OWNER, MembershipRole.MANAGER})


class SuppliersForProductInput(BaseModel):
    product_id: uuid.UUID


class CompareSupplierPricesInput(BaseModel):
    product_ids: Optional[List[uuid.UUID]] = None


class ProposePurchaseOrderInput(BaseModel):
    reorder_multiplier: Decimal = Field(default=Decimal("2.000"), ge=Decimal("1.000"), le=Decimal("10.000"))
    notes: Optional[str] = Field(default=None, max_length=500)


async def get_suppliers_for_product(
    tenant: TenantContext, db: AsyncSession, args: SuppliersForProductInput
) -> Dict[str, Any]:
    stmt = (
        select(SupplierProduct)
        .options(selectinload(SupplierProduct.supplier))
        .where(
            SupplierProduct.business_id == tenant.business_id,
            SupplierProduct.product_id == args.product_id,
        )
        .order_by(SupplierProduct.is_preferred.desc(), SupplierProduct.unit_cost.asc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "product_id": str(args.product_id),
        "suppliers": [
            {
                "supplier_id": str(sp.supplier_id),
                "supplier_name": sanitize_untrusted_text(sp.supplier.name, 140),
                "unit_cost_inr": str(sp.unit_cost),
                "lead_time_days": sp.lead_time_days,
                "is_preferred": sp.is_preferred,
            }
            for sp in rows
        ],
    }


async def compare_supplier_prices(
    tenant: TenantContext, db: AsyncSession, args: CompareSupplierPricesInput
) -> Dict[str, Any]:
    catalog = CatalogRepository(db)
    low_rows = await catalog.list_products_with_stock(tenant, low_stock_only=True)
    target_products = [p for p, _ in low_rows]
    if args.product_ids:
        id_set = set(args.product_ids)
        all_rows = await catalog.list_products_with_stock(tenant)
        target_products = [p for p, _ in all_rows if p.id in id_set]

    comparisons = []
    for prod in target_products[:15]:
        sp_stmt = (
            select(SupplierProduct)
            .options(selectinload(SupplierProduct.supplier))
            .where(
                SupplierProduct.business_id == tenant.business_id,
                SupplierProduct.product_id == prod.id,
            )
            .order_by(
                SupplierProduct.is_preferred.desc(),
                SupplierProduct.unit_cost.asc(),
            )
        )
        sp_rows = (await db.execute(sp_stmt)).scalars().all()
        quot_stmt = (
            select(SupplierQuotation)
            .options(selectinload(SupplierQuotation.supplier))
            .where(
                SupplierQuotation.business_id == tenant.business_id,
                SupplierQuotation.product_id == prod.id,
            )
            .order_by(SupplierQuotation.quoted_price.asc())
            .limit(3)
        )
        quots = (await db.execute(quot_stmt)).scalars().all()
        comparisons.append(
            {
                "product_id": str(prod.id),
                "sku": sanitize_untrusted_text(prod.sku, 64),
                "name": sanitize_untrusted_text(prod.name, 140),
                "default_cost_price_inr": str(prod.cost_price),
                "linked_suppliers": [
                    {
                        "supplier_id": str(sp.supplier_id),
                        "supplier_name": sanitize_untrusted_text(sp.supplier.name, 140),
                        "unit_cost_inr": str(sp.unit_cost),
                        "lead_time_days": sp.lead_time_days,
                        "is_preferred": sp.is_preferred,
                    }
                    for sp in sp_rows
                ],
                "recent_quotations": [
                    {
                        "supplier_id": str(q.supplier_id),
                        "supplier_name": sanitize_untrusted_text(q.supplier.name, 140),
                        "quoted_price_inr": str(q.quoted_price),
                    }
                    for q in quots
                ],
            }
        )

    return {"compared_products_count": len(comparisons), "comparisons": comparisons}


async def propose_purchase_order(
    tenant: TenantContext, db: AsyncSession, args: ProposePurchaseOrderInput
) -> Dict[str, Any]:
    """Prepare a non-mutating PO proposal for human approval (never inserts purchase_orders)."""
    catalog = CatalogRepository(db)
    low_rows = await catalog.list_products_with_stock(tenant, low_stock_only=True)
    if not low_rows:
        return {
            "has_proposal": False,
            "reason": "No low-stock products currently require replenishment.",
        }

    warehouse = await InventoryRepository(db).get_default_warehouse(tenant)

    # Find best supplier per product (or fall back to first business supplier)
    fallback_supplier = (
        await db.execute(
            select(Supplier)
            .where(Supplier.business_id == tenant.business_id)
            .order_by(Supplier.created_at.asc())
            .limit(1)
        )
    ).scalar_one_or_none()

    chosen_supplier: Optional[Supplier] = None
    proposed_items = []
    subtotal = Decimal("0.00")
    tax_amount = Decimal("0.00")

    for product, current_stock in low_rows[:10]:
        sp = (
            await db.execute(
                select(SupplierProduct)
                .options(selectinload(SupplierProduct.supplier))
                .where(
                    SupplierProduct.business_id == tenant.business_id,
                    SupplierProduct.product_id == product.id,
                )
                .order_by(
                    SupplierProduct.is_preferred.desc(),
                    SupplierProduct.unit_cost.asc(),
                )
                .limit(1)
            )
        ).scalar_one_or_none()

        if sp is not None and chosen_supplier is None:
            chosen_supplier = sp.supplier
        elif chosen_supplier is None and fallback_supplier is not None:
            chosen_supplier = fallback_supplier

        # Only include items compatible with chosen supplier (or any if fallback)
        if sp is not None and chosen_supplier and sp.supplier_id != chosen_supplier.id:
            continue

        gap = max(Decimal("1.000"), (product.reorder_level * args.reorder_multiplier) - current_stock)
        qty = gap.quantize(Decimal("1.000"))
        unit_cost = sp.unit_cost if sp is not None else product.cost_price
        line_sub = q2(qty * unit_cost)
        line_tax = q2(line_sub * product.tax_rate / Decimal("100"))
        line_total = q2(line_sub + line_tax)
        subtotal += line_sub
        tax_amount += line_tax

        proposed_items.append(
            {
                "product_id": str(product.id),
                "product_name": sanitize_untrusted_text(product.name, 140),
                "sku": sanitize_untrusted_text(product.sku, 64),
                "unit": product.unit.symbol,
                "current_stock": str(current_stock),
                "reorder_level": str(product.reorder_level),
                "quantity": str(qty),
                "unit_cost": str(unit_cost),
                "tax_rate": str(product.tax_rate),
                "line_total": str(line_total),
            }
        )

    if chosen_supplier is None or not proposed_items:
        return {
            "has_proposal": False,
            "reason": "No supplier found in this business. Add a supplier first to draft a Purchase Order.",
        }

    grand_total = q2(subtotal + tax_amount)
    return {
        "has_proposal": True,
        "action_type": "create_purchase_order",
        "title": f"Reorder PO for {chosen_supplier.name} ({len(proposed_items)} items)",
        "summary": (
            f"Draft Purchase Order to {sanitize_untrusted_text(chosen_supplier.name, 120)} "
            f"for {len(proposed_items)} low-stock SKU(s), total ₹{grand_total:.2f}."
        ),
        "proposed_payload": {
            "supplier_id": str(chosen_supplier.id),
            "supplier_name": sanitize_untrusted_text(chosen_supplier.name, 140),
            "warehouse_id": str(warehouse.id) if warehouse else None,
            "notes": sanitize_untrusted_text(
                args.notes or "AI-prepared low-stock replenishment order", 400
            ),
            "subtotal": str(q2(subtotal)),
            "tax_amount": str(q2(tax_amount)),
            "estimated_total": str(grand_total),
            "items": proposed_items,
        },
    }


SUPPLIER_TOOLS = (
    ToolSpec(
        name="get_suppliers_for_product",
        agent_slug="supplier_agent",
        description="Get linked suppliers, unit costs, and lead times for a product.",
        allowed_roles=SUPPLIER_ROLES,
        input_schema=SuppliersForProductInput,
        handler=get_suppliers_for_product,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="compare_supplier_prices",
        agent_slug="supplier_agent",
        description="Compare supplier pricing and quotations for low-stock products.",
        allowed_roles=SUPPLIER_ROLES,
        input_schema=CompareSupplierPricesInput,
        handler=compare_supplier_prices,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="propose_purchase_order",
        agent_slug="supplier_agent",
        description="Prepare a structured Purchase Order proposal for human approval (does not create PO).",
        allowed_roles=SUPPLIER_ROLES,
        input_schema=ProposePurchaseOrderInput,
        handler=propose_purchase_order,  # type: ignore[arg-type]
    ),
)
