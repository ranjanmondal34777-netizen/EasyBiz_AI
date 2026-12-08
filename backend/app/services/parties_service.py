from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.billing import Invoice, InvoiceStatus, Payment
from app.models.parties import Customer, CustomerPayment
from app.models.sales import PaymentMethod, Sale, SaleStatus
from app.repositories.audit_repo import AuditRepository
from app.repositories.parties_repo import PartiesRepository
from app.schemas.parties import (
    CustomerAddressResponse,
    CustomerCreate,
    CustomerDetailResponse,
    CustomerKhataEntry,
    CustomerKhataSummary,
    CustomerPaymentCreate,
    CustomerPaymentResponse,
    CustomerPurchaseSummary,
    CustomerResponse,
    CustomerSaleHistoryItem,
    CustomerUpdate,
    SupplierCreate,
    SupplierResponse,
    SupplierUpdate,
)
from app.services.ledger_service import LedgerService
from app.services.tax_service import q2


class PartiesService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.parties = PartiesRepository(db)
        self.ledger = LedgerService(db)
        self.audit = AuditRepository(db)

    # --- Customers ---
    async def list_customers(
        self, tenant: TenantContext, *, search: Optional[str] = None
    ) -> List[CustomerResponse]:
        rows = await self.parties.list_customers(tenant, search=search)
        inv_due_rows = (
            await self.db.execute(
                select(
                    Invoice.customer_id,
                    func.coalesce(func.sum(Invoice.balance_due), Decimal("0.00")),
                )
                .where(
                    Invoice.business_id == tenant.business_id,
                    Invoice.customer_id.is_not(None),
                    Invoice.status.in_(
                        [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]
                    ),
                    Invoice.balance_due > Decimal("0.00"),
                )
                .group_by(Invoice.customer_id)
            )
        ).all()
        inv_due_map: Dict[uuid.UUID, Decimal] = {
            cid: Decimal(due) for cid, due in inv_due_rows if cid is not None
        }
        result: List[CustomerResponse] = []
        for c in rows:
            pos_due = Decimal(c.outstanding_balance or Decimal("0.00"))
            inv_due = inv_due_map.get(c.id, Decimal("0.00"))
            resp = CustomerResponse.model_validate(c)
            resp.outstanding_balance = q2(pos_due + inv_due)
            result.append(resp)
        return result

    async def create_customer(
        self, tenant: TenantContext, payload: CustomerCreate
    ) -> CustomerDetailResponse:
        customer = await self.parties.create_customer(
            tenant,
            name=payload.name,
            phone=payload.phone,
            email=str(payload.email) if payload.email else None,
            gstin=payload.gstin,
            notes=payload.notes,
            addresses=[a.model_dump() for a in payload.addresses],
        )
        await self.db.commit()
        return await self.get_customer_detail(tenant, customer.id)

    async def get_customer_detail(
        self, tenant: TenantContext, customer_id: uuid.UUID
    ) -> CustomerDetailResponse:
        customer = await self.parties.get_customer(tenant, customer_id)
        if customer is None:
            raise NotFoundError("Customer not found")

        (
            total_orders,
            completed_orders,
            total_spent,
            last_purchase_at,
        ) = await self.parties.get_customer_sales_summary(tenant, customer_id)
        recent = await self.parties.list_customer_recent_sales(tenant, customer_id)

        credit_sales = (
            await self.db.execute(
                select(Sale)
                .where(
                    Sale.business_id == tenant.business_id,
                    Sale.customer_id == customer_id,
                    Sale.payment_method == PaymentMethod.CREDIT,
                    Sale.status == SaleStatus.COMPLETED,
                )
                .order_by(Sale.created_at.desc())
            )
        ).scalars().all()

        invoices = (
            await self.db.execute(
                select(Invoice)
                .where(
                    Invoice.business_id == tenant.business_id,
                    Invoice.customer_id == customer_id,
                    Invoice.status.in_(
                        [
                            InvoiceStatus.ISSUED,
                            InvoiceStatus.PARTIALLY_PAID,
                            InvoiceStatus.PAID,
                        ]
                    ),
                )
                .order_by(Invoice.created_at.desc())
            )
        ).scalars().all()

        direct_inv_payments = (
            await self.db.execute(
                select(Payment)
                .where(
                    Payment.business_id == tenant.business_id,
                    Payment.customer_id == customer_id,
                )
                .order_by(Payment.created_at.desc())
            )
        ).scalars().all()

        khata_payments = (
            await self.db.execute(
                select(CustomerPayment)
                .where(
                    CustomerPayment.business_id == tenant.business_id,
                    CustomerPayment.customer_id == customer_id,
                )
                .order_by(CustomerPayment.created_at.desc())
            )
        ).scalars().all()

        pos_credit_balance = q2(customer.outstanding_balance or Decimal("0.00"))
        invoice_due_balance = q2(
            sum(
                (
                    inv.balance_due
                    for inv in invoices
                    if inv.status in (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID)
                    and inv.balance_due > Decimal("0.00")
                ),
                Decimal("0.00"),
            )
        )
        combined_outstanding = q2(pos_credit_balance + invoice_due_balance)
        total_credit_given = q2(
            sum((s.total_amount for s in credit_sales), Decimal("0.00"))
            + sum((inv.grand_total for inv in invoices), Decimal("0.00"))
        )
        total_paid = q2(
            sum((p.amount for p in khata_payments), Decimal("0.00"))
            + sum((p.amount for p in direct_inv_payments), Decimal("0.00"))
        )

        khata_entries: List[CustomerKhataEntry] = []
        for s in credit_sales:
            khata_entries.append(
                CustomerKhataEntry(
                    id=f"sale-{s.id}",
                    entry_type="credit_sale",
                    reference_number=s.sale_number,
                    amount=q2(s.total_amount),
                    payment_method="credit",
                    notes=s.notes or "Quick POS Credit (Udhaar)",
                    occurred_at=s.created_at,
                )
            )
        for inv in invoices:
            khata_entries.append(
                CustomerKhataEntry(
                    id=f"inv-{inv.id}",
                    entry_type="invoice",
                    reference_number=inv.invoice_number or "INV",
                    amount=q2(inv.grand_total),
                    payment_method="invoice",
                    notes=f"Due: ₹{inv.balance_due:.2f}"
                    if inv.balance_due > Decimal("0.00")
                    else "Settled",
                    occurred_at=inv.finalized_at or inv.created_at,
                )
            )
        for kp in khata_payments:
            khata_entries.append(
                CustomerKhataEntry(
                    id=f"kpay-{kp.id}",
                    entry_type="payment",
                    reference_number=f"PAY-{str(kp.id)[:8].upper()}",
                    amount=q2(kp.amount),
                    payment_method=kp.payment_method.value,
                    notes=kp.notes or "Khata payment received",
                    occurred_at=kp.created_at,
                )
            )
        for ip in direct_inv_payments:
            khata_entries.append(
                CustomerKhataEntry(
                    id=f"ipay-{ip.id}",
                    entry_type="payment",
                    reference_number=ip.reference_number
                    or f"INV-PAY-{str(ip.id)[:6].upper()}",
                    amount=q2(ip.amount),
                    payment_method=ip.method.value,
                    notes=ip.notes or "Invoice payment received",
                    occurred_at=ip.created_at,
                )
            )
        khata_entries.sort(key=lambda e: e.occurred_at, reverse=True)

        return CustomerDetailResponse(
            id=customer.id,
            business_id=customer.business_id,
            name=customer.name,
            phone=customer.phone,
            email=customer.email,
            gstin=customer.gstin,
            notes=customer.notes,
            outstanding_balance=combined_outstanding,
            created_at=customer.created_at,
            addresses=[
                CustomerAddressResponse.model_validate(a)
                for a in customer.addresses
            ],
            purchase_summary=CustomerPurchaseSummary(
                total_orders=total_orders,
                completed_orders=completed_orders,
                total_spent=total_spent,
                last_purchase_at=last_purchase_at,
            ),
            recent_sales=[
                CustomerSaleHistoryItem(
                    id=s.id,
                    sale_number=s.sale_number,
                    status=s.status.value,
                    total_amount=s.total_amount,
                    payment_method=s.payment_method.value,
                    created_at=s.created_at,
                )
                for s in recent
            ],
            khata_summary=CustomerKhataSummary(
                total_credit_given=total_credit_given,
                total_paid=total_paid,
                pos_credit_balance=pos_credit_balance,
                invoice_due_balance=invoice_due_balance,
                outstanding_balance=combined_outstanding,
            ),
            khata_entries=khata_entries,
            payments=[
                CustomerPaymentResponse.model_validate(kp) for kp in khata_payments
            ],
        )

    async def record_customer_payment(
        self,
        tenant: TenantContext,
        customer_id: uuid.UUID,
        payload: CustomerPaymentCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> CustomerDetailResponse:
        cust_stmt = (
            select(Customer)
            .where(
                Customer.id == customer_id,
                Customer.business_id == tenant.business_id,
            )
            .with_for_update()
        )
        customer = (await self.db.execute(cust_stmt)).scalar_one_or_none()
        if customer is None:
            raise NotFoundError("Customer not found")

        open_invs_stmt = (
            select(Invoice)
            .where(
                Invoice.business_id == tenant.business_id,
                Invoice.customer_id == customer_id,
                Invoice.status.in_(
                    [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]
                ),
                Invoice.balance_due > Decimal("0.00"),
            )
            .order_by(Invoice.due_date.asc().nulls_last(), Invoice.invoice_date.asc())
            .with_for_update()
        )
        open_invoices = (await self.db.execute(open_invs_stmt)).scalars().all()

        pos_due = q2(customer.outstanding_balance or Decimal("0.00"))
        inv_due = q2(sum((inv.balance_due for inv in open_invoices), Decimal("0.00")))
        total_due = q2(pos_due + inv_due)

        if total_due <= Decimal("0.00"):
            raise ConflictError("Customer has no pending Khata or invoice balance")

        pay_amount = q2(payload.amount)
        if pay_amount > total_due:
            raise AppException(
                message=f"Payment amount (₹{pay_amount:.2f}) exceeds pending balance (₹{total_due:.2f})",
                status_code=422,
                code="payment_exceeds_balance",
            )

        remaining = pay_amount
        if pos_due > Decimal("0.00"):
            applied_pos = min(pos_due, remaining)
            customer.outstanding_balance = q2(pos_due - applied_pos)
            remaining = q2(remaining - applied_pos)

        for inv in open_invoices:
            if remaining <= Decimal("0.00"):
                break
            applied_inv = min(inv.balance_due, remaining)
            inv.amount_paid = q2(inv.amount_paid + applied_inv)
            inv.balance_due = q2(inv.balance_due - applied_inv)
            inv.status = (
                InvoiceStatus.PAID
                if inv.balance_due == Decimal("0.00")
                else InvoiceStatus.PARTIALLY_PAID
            )
            remaining = q2(remaining - applied_inv)

        payment_date = payload.payment_date or datetime.now(timezone.utc).date()
        payment = CustomerPayment(
            business_id=tenant.business_id,
            customer_id=customer.id,
            amount=pay_amount,
            payment_method=payload.payment_method,
            payment_date=payment_date,
            notes=payload.notes.strip() if payload.notes else None,
            created_by=tenant.user_id,
        )
        self.db.add(payment)
        await self.db.flush()

        je = await self.ledger.post_customer_payment_received(
            tenant, payment, customer_name=customer.name
        )
        payment.journal_entry_id = je.id

        await self.audit.append(
            action="customer.payment_recorded",
            entity_type="customer_payment",
            entity_id=str(payment.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "customer_id": str(customer.id),
                "customer_name": customer.name,
                "amount": str(payment.amount),
                "payment_method": payment.payment_method.value,
                "journal_entry_id": str(je.id),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        return await self.get_customer_detail(tenant, customer.id)

    async def update_customer(
        self,
        tenant: TenantContext,
        customer_id: uuid.UUID,
        payload: CustomerUpdate,
    ) -> CustomerDetailResponse:
        customer = await self.parties.get_customer(tenant, customer_id)
        if customer is None:
            raise NotFoundError("Customer not found")

        data = payload.model_dump(exclude_unset=True)
        for field in ("name", "phone", "email", "gstin", "notes"):
            if field in data:
                val = data[field]
                if isinstance(val, str):
                    val = val.strip()
                    if field == "email":
                        val = val.lower()
                setattr(customer, field, val)

        await self.db.commit()
        return await self.get_customer_detail(tenant, customer.id)

    # --- Suppliers ---
    async def list_suppliers(
        self, tenant: TenantContext, *, search: Optional[str] = None
    ) -> List[SupplierResponse]:
        rows = await self.parties.list_suppliers(tenant, search=search)
        return [SupplierResponse.model_validate(s) for s in rows]

    async def create_supplier(
        self, tenant: TenantContext, payload: SupplierCreate
    ) -> SupplierResponse:
        supplier = await self.parties.create_supplier(
            tenant,
            name=payload.name,
            contact_person=payload.contact_person,
            phone=payload.phone,
            email=str(payload.email) if payload.email else None,
            gstin=payload.gstin,
            address=payload.address,
        )
        await self.db.commit()
        await self.db.refresh(supplier)
        return SupplierResponse.model_validate(supplier)

    async def update_supplier(
        self,
        tenant: TenantContext,
        supplier_id: uuid.UUID,
        payload: SupplierUpdate,
    ) -> SupplierResponse:
        supplier = await self.parties.get_supplier(tenant, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found")

        data = payload.model_dump(exclude_unset=True)
        for field in ("name", "contact_person", "phone", "email", "gstin", "address"):
            if field in data:
                val = data[field]
                if isinstance(val, str):
                    val = val.strip()
                    if field == "email":
                        val = val.lower()
                setattr(supplier, field, val)

        await self.db.commit()
        await self.db.refresh(supplier)
        return SupplierResponse.model_validate(supplier)
