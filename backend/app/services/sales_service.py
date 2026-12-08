from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.inventory import MovementType
from app.models.parties import Customer
from app.models.sales import PaymentMethod, Refund, Sale, SaleItem, SaleStatus
from app.repositories.audit_repo import AuditRepository
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.inventory_repo import InventoryRepository
from app.repositories.parties_repo import PartiesRepository
from app.repositories.sales_repo import SalesRepository
from app.schemas.sales import (
    RefundCreate,
    RefundResponse,
    SaleCreate,
    SaleItemResponse,
    SaleResponse,
)
from app.services.ledger_service import LedgerService

TWO_PLACES = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class SalesService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.sales = SalesRepository(db)
        self.catalog = CatalogRepository(db)
        self.inventory = InventoryRepository(db)
        self.parties = PartiesRepository(db)
        self.audit = AuditRepository(db)
        self.ledger = LedgerService(db)

    async def create_sale(
        self,
        tenant: TenantContext,
        payload: SaleCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> SaleResponse:
        # Resolve branch
        if payload.branch_id is not None:
            branch = await self.sales.get_branch(tenant, payload.branch_id)
        else:
            branch = await self.sales.get_default_branch(tenant)
        if branch is None:
            raise NotFoundError("Branch not found")

        # Resolve warehouse
        if payload.warehouse_id is not None:
            warehouse = await self.inventory.get_warehouse(
                tenant, payload.warehouse_id
            )
        else:
            warehouse = await self.inventory.get_default_warehouse(tenant)
        if warehouse is None:
            raise NotFoundError("Warehouse not found")

        # Resolve optional customer (required for Credit / Udhaar)
        if payload.payment_method == PaymentMethod.CREDIT and payload.customer_id is None:
            raise AppException(
                message="A customer must be selected for Credit (Udhaar) sales",
                status_code=422,
                code="customer_required_for_credit",
            )
        customer: Optional[Customer] = None
        if payload.customer_id is not None:
            cust_stmt = (
                select(Customer)
                .where(
                    Customer.id == payload.customer_id,
                    Customer.business_id == tenant.business_id,
                )
            )
            if payload.payment_method == PaymentMethod.CREDIT:
                cust_stmt = cust_stmt.with_for_update()
            customer = (await self.db.execute(cust_stmt)).scalar_one_or_none()
            if customer is None:
                raise NotFoundError("Customer not found")

        # Load products & aggregate requested quantities per product_id
        requested_by_product: Dict[uuid.UUID, Decimal] = defaultdict(
            lambda: Decimal("0.000")
        )
        for item in payload.items:
            requested_by_product[item.product_id] += item.quantity

        products_by_id = {}
        for pid in sorted(requested_by_product.keys()):
            product = await self.catalog.get_product(tenant, pid)
            if product is None or not product.is_active:
                raise NotFoundError(f"Product {pid} not found or inactive")
            products_by_id[pid] = product

        # Acquire row-level FOR UPDATE locks in deterministic product_id order
        locked_balances = {}
        for pid in sorted(requested_by_product.keys()):
            product = products_by_id[pid]
            balance = await self.inventory.get_balance_for_update(
                tenant, product_id=pid, warehouse_id=warehouse.id
            )
            available = balance.quantity if balance is not None else Decimal("0.000")
            needed = requested_by_product[pid]
            if available < needed:
                raise AppException(
                    message=(
                        f"Insufficient stock for '{product.name}': "
                        f"available {available}, requested {needed}"
                    ),
                    status_code=422,
                    code="insufficient_stock",
                )
            assert balance is not None
            locked_balances[pid] = balance

        # Calculate line totals deterministically using Decimal
        subtotal = Decimal("0.00")
        items_discount = Decimal("0.00")
        tax_amount = Decimal("0.00")
        sale_items: List[SaleItem] = []

        for item in payload.items:
            product = products_by_id[item.product_id]
            unit_price = (
                item.unit_price
                if item.unit_price is not None
                else product.selling_price
            )
            tax_rate = (
                item.tax_rate if item.tax_rate is not None else product.tax_rate
            )

            gross = _q2(item.quantity * unit_price)
            if item.discount_amount > gross:
                raise AppException(
                    message=f"Item discount cannot exceed line amount for '{product.name}'",
                    status_code=422,
                    code="invalid_discount",
                )
            taxable = gross - item.discount_amount
            item_tax = _q2(taxable * tax_rate / Decimal("100"))
            line_total = taxable + item_tax

            subtotal += gross
            items_discount += item.discount_amount
            tax_amount += item_tax

            sale_items.append(
                SaleItem(
                    product_id=product.id,
                    quantity=item.quantity,
                    unit_price=unit_price,
                    discount_amount=item.discount_amount,
                    tax_rate=tax_rate,
                    line_total=line_total,
                )
            )

        total_discount = _q2(items_discount + payload.discount_amount)
        total_amount = _q2(subtotal - total_discount + tax_amount)
        if total_amount < Decimal("0.00"):
            raise AppException(
                message="Order discount cannot exceed sale total",
                status_code=422,
                code="invalid_discount",
            )

        sale_number = await self.sales.next_sale_number(tenant)
        sale = Sale(
            business_id=tenant.business_id,
            branch_id=branch.id,
            warehouse_id=warehouse.id,
            customer_id=payload.customer_id,
            sale_number=sale_number,
            status=SaleStatus.COMPLETED,
            subtotal=_q2(subtotal),
            discount_amount=total_discount,
            tax_amount=_q2(tax_amount),
            total_amount=total_amount,
            payment_method=payload.payment_method,
            notes=payload.notes.strip() if payload.notes else None,
            created_by=tenant.user_id,
        )
        self.db.add(sale)
        await self.db.flush()

        for si in sale_items:
            si.sale_id = sale.id
            self.db.add(si)

        # Increment customer Khata balance and post AR ledger entry for Credit (Udhaar) sales
        if payload.payment_method == PaymentMethod.CREDIT and customer is not None:
            customer.outstanding_balance = _q2(
                (customer.outstanding_balance or Decimal("0.00")) + sale.total_amount
            )
            await self.ledger.post_credit_sale_receivable(tenant, sale)

        # Deduct stock & record immutable stock movements
        for pid in sorted(requested_by_product.keys()):
            qty = requested_by_product[pid]
            locked_balances[pid].quantity = locked_balances[pid].quantity - qty
            await self.inventory.record_movement(
                tenant,
                product_id=pid,
                warehouse_id=warehouse.id,
                movement_type=MovementType.SALE_OUT,
                quantity_delta=-qty,
                reference_type="sale",
                reference_id=str(sale.id),
                notes=f"Sale {sale.sale_number}",
            )

        await self.audit.append(
            action="sale.created",
            entity_type="sale",
            entity_id=str(sale.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "sale_number": sale.sale_number,
                "total_amount": str(sale.total_amount),
                "payment_method": sale.payment_method.value,
                "item_count": len(sale_items),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        loaded = await self.sales.get_sale(tenant, sale.id)
        assert loaded is not None
        return self._to_sale_response(loaded)

    async def list_sales(
        self, tenant: TenantContext, *, limit: int = 50
    ) -> List[SaleResponse]:
        rows = await self.sales.list_sales(tenant, limit=limit)
        return [self._to_sale_response(s) for s in rows]

    async def get_sale(
        self, tenant: TenantContext, sale_id: uuid.UUID
    ) -> SaleResponse:
        sale = await self.sales.get_sale(tenant, sale_id)
        if sale is None:
            raise NotFoundError("Sale not found")
        return self._to_sale_response(sale)

    async def refund_sale(
        self,
        tenant: TenantContext,
        sale_id: uuid.UUID,
        payload: RefundCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> SaleResponse:
        sale = await self.sales.get_sale(tenant, sale_id, for_update=True)
        if sale is None:
            raise NotFoundError("Sale not found")
        if sale.status == SaleStatus.REFUNDED:
            raise ConflictError("Sale has already been refunded")

        refund = Refund(
            business_id=tenant.business_id,
            sale_id=sale.id,
            reason=payload.reason.strip(),
            refund_amount=sale.total_amount,
            created_by=tenant.user_id,
        )
        self.db.add(refund)
        await self.db.flush()

        # Restore stock via return_in movements in deterministic product_id order
        restore_by_product: Dict[uuid.UUID, Decimal] = defaultdict(
            lambda: Decimal("0.000")
        )
        for item in sale.items:
            restore_by_product[item.product_id] += item.quantity

        for pid in sorted(restore_by_product.keys()):
            qty = restore_by_product[pid]
            balance = await self.inventory.get_or_create_balance_for_update(
                tenant, product_id=pid, warehouse_id=sale.warehouse_id
            )
            balance.quantity = balance.quantity + qty
            await self.inventory.record_movement(
                tenant,
                product_id=pid,
                warehouse_id=sale.warehouse_id,
                movement_type=MovementType.RETURN_IN,
                quantity_delta=qty,
                reference_type="refund",
                reference_id=str(refund.id),
                notes=f"Refund for {sale.sale_number}: {payload.reason.strip()}",
            )

        sale.status = SaleStatus.REFUNDED

        if (
            sale.payment_method == PaymentMethod.CREDIT
            and sale.customer_id is not None
        ):
            cust_stmt = (
                select(Customer)
                .where(
                    Customer.id == sale.customer_id,
                    Customer.business_id == tenant.business_id,
                )
                .with_for_update()
            )
            credit_cust = (await self.db.execute(cust_stmt)).scalar_one_or_none()
            if credit_cust is not None:
                credit_cust.outstanding_balance = max(
                    Decimal("0.00"),
                    _q2(
                        (credit_cust.outstanding_balance or Decimal("0.00"))
                        - sale.total_amount
                    ),
                )
            await self.ledger.post_credit_sale_refund(tenant, sale, refund)

        await self.audit.append(
            action="sale.refunded",
            entity_type="refund",
            entity_id=str(refund.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "sale_id": str(sale.id),
                "sale_number": sale.sale_number,
                "refund_amount": str(refund.refund_amount),
                "reason": refund.reason,
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        loaded = await self.sales.get_sale(tenant, sale.id)
        assert loaded is not None
        return self._to_sale_response(loaded)

    @staticmethod
    def _to_sale_response(sale: Sale) -> SaleResponse:
        return SaleResponse(
            id=sale.id,
            business_id=sale.business_id,
            branch_id=sale.branch_id,
            warehouse_id=sale.warehouse_id,
            customer_id=sale.customer_id,
            customer_name=sale.customer.name if sale.customer else None,
            sale_number=sale.sale_number,
            status=sale.status,
            subtotal=sale.subtotal,
            discount_amount=sale.discount_amount,
            tax_amount=sale.tax_amount,
            total_amount=sale.total_amount,
            payment_method=sale.payment_method,
            notes=sale.notes,
            created_by=sale.created_by,
            created_at=sale.created_at,
            items=[
                SaleItemResponse(
                    id=si.id,
                    product_id=si.product_id,
                    product_name=si.product.name,
                    sku=si.product.sku,
                    unit_symbol=si.product.unit.symbol,
                    quantity=si.quantity,
                    unit_price=si.unit_price,
                    discount_amount=si.discount_amount,
                    tax_rate=si.tax_rate,
                    line_total=si.line_total,
                )
                for si in sale.items
            ],
            refunds=[RefundResponse.model_validate(r) for r in sale.refunds],
        )
