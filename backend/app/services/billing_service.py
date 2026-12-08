from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.billing import (
    CreditNote,
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    Payment,
    PricingMode,
)
from app.models.inventory import MovementType
from app.repositories.audit_repo import AuditRepository
from app.repositories.billing_repo import BillingRepository
from app.repositories.business_repo import BusinessRepository
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.inventory_repo import InventoryRepository
from app.repositories.parties_repo import PartiesRepository
from app.repositories.sales_repo import SalesRepository
from app.schemas.billing import (
    CreditNoteCreate,
    CreditNoteResponse,
    InvoiceCreate,
    InvoiceItemCreate,
    InvoiceItemResponse,
    InvoiceResponse,
    InvoiceUpdate,
    PaymentCreate,
    PaymentResponse,
)
from app.services.ledger_service import LedgerService
from app.services.pdf_service import generate_invoice_pdf
from app.services.tax_service import (
    GstTaxService,
    extract_state_code_from_gstin,
    q2,
)


class BillingService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.billing = BillingRepository(db)
        self.businesses = BusinessRepository(db)
        self.sales = SalesRepository(db)
        self.catalog = CatalogRepository(db)
        self.inventory = InventoryRepository(db)
        self.parties = PartiesRepository(db)
        self.ledger = LedgerService(db)
        self.audit = AuditRepository(db)

    async def list_invoices(
        self,
        tenant: TenantContext,
        *,
        status: Optional[InvoiceStatus] = None,
    ) -> List[InvoiceResponse]:
        rows = await self.billing.list_invoices(tenant, status=status)
        return [self._to_invoice_response(inv) for inv in rows]

    async def get_invoice(
        self, tenant: TenantContext, invoice_id: uuid.UUID
    ) -> InvoiceResponse:
        inv = await self.billing.get_invoice(tenant, invoice_id)
        if inv is None:
            raise NotFoundError("Invoice not found")
        return self._to_invoice_response(inv)

    async def create_invoice(
        self,
        tenant: TenantContext,
        payload: InvoiceCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> InvoiceResponse:
        business = await self.businesses.get_for_tenant(tenant)
        if business is None:
            raise NotFoundError("Business not found")

        if payload.branch_id is not None:
            branch = await self.sales.get_branch(tenant, payload.branch_id)
        else:
            branch = await self.sales.get_default_branch(tenant)
        if branch is None:
            raise NotFoundError("Branch not found")

        customer_id = payload.customer_id
        raw_items = list(payload.items)

        if payload.sale_id is not None:
            sale = await self.sales.get_sale(tenant, payload.sale_id)
            if sale is None:
                raise NotFoundError("Sale not found")
            if customer_id is None:
                customer_id = sale.customer_id
            if not raw_items:
                raw_items = [
                    InvoiceItemCreate(
                        product_id=si.product_id,
                        description=si.product.name,
                        hsn_sac=si.product.hsn_sac,
                        quantity=si.quantity,
                        unit_price=si.unit_price,
                        discount_amount=si.discount_amount,
                        tax_rate=si.tax_rate,
                    )
                    for si in sale.items
                ]

        if customer_id is not None:
            customer = await self.parties.get_customer(tenant, customer_id)
            if customer is None:
                raise NotFoundError("Customer not found")

        place_of_supply = (
            payload.place_of_supply_state
            or extract_state_code_from_gstin(business.gstin)
            or "27"
        )
        invoice_date = payload.invoice_date or datetime.now(timezone.utc).date()

        computed_items, totals = await self._build_items_and_totals(
            tenant=tenant,
            business_gstin=business.gstin,
            place_of_supply=place_of_supply,
            pricing_mode=payload.pricing_mode,
            items=raw_items,
        )

        invoice = Invoice(
            business_id=tenant.business_id,
            branch_id=branch.id,
            sale_id=payload.sale_id,
            customer_id=customer_id,
            invoice_number=None,
            invoice_date=invoice_date,
            due_date=payload.due_date,
            place_of_supply_state=place_of_supply,
            pricing_mode=payload.pricing_mode,
            status=InvoiceStatus.DRAFT,
            subtotal=totals["subtotal"],
            discount_total=totals["discount_total"],
            cgst_total=totals["cgst_total"],
            sgst_total=totals["sgst_total"],
            igst_total=totals["igst_total"],
            grand_total=totals["grand_total"],
            amount_paid=Decimal("0.00"),
            balance_due=totals["grand_total"],
            notes=payload.notes.strip() if payload.notes else None,
            created_by=tenant.user_id,
        )
        self.db.add(invoice)
        await self.db.flush()

        for item in computed_items:
            item.invoice_id = invoice.id
            self.db.add(item)

        await self.audit.append(
            action="invoice.created_draft",
            entity_type="invoice",
            entity_id=str(invoice.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={"grand_total": str(invoice.grand_total)},
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        loaded = await self.billing.get_invoice(tenant, invoice.id)
        assert loaded is not None
        return self._to_invoice_response(loaded)

    async def update_draft_invoice(
        self,
        tenant: TenantContext,
        invoice_id: uuid.UUID,
        payload: InvoiceUpdate,
    ) -> InvoiceResponse:
        invoice = await self.billing.get_invoice(tenant, invoice_id, for_update=True)
        if invoice is None:
            raise NotFoundError("Invoice not found")
        if invoice.status != InvoiceStatus.DRAFT:
            raise ConflictError(
                f"Cannot modify invoice in '{invoice.status.value}' status; use a credit note"
            )

        business = await self.businesses.get_for_tenant(tenant)
        assert business is not None

        data = payload.model_dump(exclude_unset=True)
        if "customer_id" in data:
            if data["customer_id"] is not None:
                customer = await self.parties.get_customer(tenant, data["customer_id"])
                if customer is None:
                    raise NotFoundError("Customer not found")
            invoice.customer_id = data["customer_id"]

        if "invoice_date" in data and data["invoice_date"] is not None:
            invoice.invoice_date = data["invoice_date"]
        if "due_date" in data:
            invoice.due_date = data["due_date"]
        if "place_of_supply_state" in data and data["place_of_supply_state"]:
            invoice.place_of_supply_state = data["place_of_supply_state"]
        if "pricing_mode" in data and data["pricing_mode"] is not None:
            invoice.pricing_mode = data["pricing_mode"]
        if "notes" in data:
            invoice.notes = data["notes"].strip() if data["notes"] else None

        items_input = (
            payload.items
            if payload.items is not None
            else [
                InvoiceItemCreate(
                    product_id=it.product_id,
                    description=it.description,
                    hsn_sac=it.hsn_sac,
                    quantity=it.quantity,
                    unit_price=it.unit_price,
                    discount_amount=it.discount_amount,
                    tax_rate=it.tax_rate,
                )
                for it in invoice.items
            ]
        )
        if len(items_input) == 0:
            raise AppException(
                message="Invoice must contain at least one item",
                status_code=422,
                code="invalid_invoice",
            )

        computed_items, totals = await self._build_items_and_totals(
            tenant=tenant,
            business_gstin=business.gstin,
            place_of_supply=invoice.place_of_supply_state,
            pricing_mode=invoice.pricing_mode,
            items=items_input,
        )

        # Replace existing draft items
        for old_item in list(invoice.items):
            await self.db.delete(old_item)
        await self.db.flush()

        for item in computed_items:
            item.invoice_id = invoice.id
            self.db.add(item)

        invoice.subtotal = totals["subtotal"]
        invoice.discount_total = totals["discount_total"]
        invoice.cgst_total = totals["cgst_total"]
        invoice.sgst_total = totals["sgst_total"]
        invoice.igst_total = totals["igst_total"]
        invoice.grand_total = totals["grand_total"]
        invoice.balance_due = totals["grand_total"]

        await self.db.commit()
        loaded = await self.billing.get_invoice(tenant, invoice.id)
        assert loaded is not None
        return self._to_invoice_response(loaded)

    async def delete_draft_invoice(
        self,
        tenant: TenantContext,
        invoice_id: uuid.UUID,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> None:
        invoice = await self.billing.get_invoice(tenant, invoice_id, for_update=True)
        if invoice is None:
            raise NotFoundError("Invoice not found")
        if invoice.status != InvoiceStatus.DRAFT:
            raise ConflictError(
                f"Cannot delete invoice in '{invoice.status.value}' status; issue a credit note instead"
            )
        await self.db.delete(invoice)
        await self.audit.append(
            action="invoice.deleted_draft",
            entity_type="invoice",
            entity_id=str(invoice_id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

    async def finalize_invoice(
        self,
        tenant: TenantContext,
        invoice_id: uuid.UUID,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> InvoiceResponse:
        invoice = await self.billing.get_invoice(tenant, invoice_id, for_update=True)
        if invoice is None:
            raise NotFoundError("Invoice not found")
        if invoice.status != InvoiceStatus.DRAFT:
            raise ConflictError("Only draft invoices can be finalized")

        invoice.invoice_number = await self.billing.next_invoice_number(
            tenant, invoice.invoice_date.year
        )
        invoice.status = InvoiceStatus.ISSUED
        invoice.finalized_at = datetime.now(timezone.utc)

        je = await self.ledger.post_invoice_finalized(tenant, invoice)

        await self.audit.append(
            action="invoice.finalized",
            entity_type="invoice",
            entity_id=str(invoice.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "invoice_number": invoice.invoice_number,
                "grand_total": str(invoice.grand_total),
                "journal_entry_id": str(je.id),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        loaded = await self.billing.get_invoice(tenant, invoice.id)
        assert loaded is not None
        return self._to_invoice_response(loaded)

    async def render_invoice_pdf(
        self, tenant: TenantContext, invoice_id: uuid.UUID
    ) -> tuple[bytes, str]:
        invoice = await self.billing.get_invoice(tenant, invoice_id)
        if invoice is None:
            raise NotFoundError("Invoice not found")
        business = await self.businesses.get_for_tenant(tenant)
        if business is None:
            raise NotFoundError("Business not found")

        pdf_bytes = generate_invoice_pdf(
            business=business,
            invoice=invoice,
            customer_name=invoice.customer.name if invoice.customer else None,
            customer_gstin=invoice.customer.gstin if invoice.customer else None,
        )
        filename = f"{invoice.invoice_number or 'draft-invoice'}.pdf"
        return pdf_bytes, filename

    async def list_payments(self, tenant: TenantContext) -> List[PaymentResponse]:
        rows = await self.billing.list_payments(tenant)
        return [PaymentResponse.model_validate(p) for p in rows]

    async def record_payment(
        self,
        tenant: TenantContext,
        payload: PaymentCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> PaymentResponse:
        invoice = await self.billing.get_invoice(
            tenant, payload.invoice_id, for_update=True
        )
        if invoice is None:
            raise NotFoundError("Invoice not found")
        if invoice.status not in (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID):
            raise ConflictError(
                f"Cannot record payment for invoice in '{invoice.status.value}' status"
            )
        if payload.amount > invoice.balance_due:
            raise AppException(
                message=f"Payment amount ({payload.amount}) exceeds balance due ({invoice.balance_due})",
                status_code=422,
                code="overpayment",
            )

        payment_date = payload.payment_date or datetime.now(timezone.utc).date()
        payment = Payment(
            business_id=tenant.business_id,
            invoice_id=invoice.id,
            customer_id=invoice.customer_id,
            payment_date=payment_date,
            amount=q2(payload.amount),
            method=payload.method,
            reference_number=payload.reference_number.strip()
            if payload.reference_number
            else None,
            notes=payload.notes.strip() if payload.notes else None,
            created_by=tenant.user_id,
        )
        self.db.add(payment)
        await self.db.flush()

        invoice.amount_paid = q2(invoice.amount_paid + payment.amount)
        invoice.balance_due = q2(invoice.balance_due - payment.amount)
        invoice.status = (
            InvoiceStatus.PAID
            if invoice.balance_due == Decimal("0.00")
            else InvoiceStatus.PARTIALLY_PAID
        )

        je = await self.ledger.post_payment_received(tenant, payment, invoice)

        await self.audit.append(
            action="payment.recorded",
            entity_type="payment",
            entity_id=str(payment.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "invoice_id": str(invoice.id),
                "invoice_number": invoice.invoice_number,
                "amount": str(payment.amount),
                "journal_entry_id": str(je.id),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(payment)
        return PaymentResponse.model_validate(payment)

    async def issue_credit_note(
        self,
        tenant: TenantContext,
        invoice_id: uuid.UUID,
        payload: CreditNoteCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> CreditNoteResponse:
        invoice = await self.billing.get_invoice(tenant, invoice_id, for_update=True)
        if invoice is None:
            raise NotFoundError("Invoice not found")
        if invoice.status not in (
            InvoiceStatus.ISSUED,
            InvoiceStatus.PARTIALLY_PAID,
            InvoiceStatus.PAID,
        ):
            raise ConflictError("Credit notes can only be issued on finalized invoices")

        already_credited = sum(
            (cn.total_amount for cn in invoice.credit_notes), Decimal("0.00")
        )
        max_creditable = q2(invoice.grand_total - already_credited)
        if max_creditable <= Decimal("0.00"):
            raise ConflictError("Invoice has already been fully credited")

        restock_items: List[tuple[uuid.UUID, Decimal]] = []
        if payload.items:
            subtotal = Decimal("0.00")
            cgst = Decimal("0.00")
            sgst = Decimal("0.00")
            igst = Decimal("0.00")
            target_total = Decimal("0.00")

            items_by_id = {it.id: it for it in invoice.items}
            items_by_prod = {
                it.product_id: it for it in invoice.items if it.product_id is not None
            }
            for req in payload.items:
                inv_item = (
                    items_by_id.get(req.invoice_item_id)
                    if req.invoice_item_id
                    else (items_by_prod.get(req.product_id) if req.product_id else None)
                )
                if inv_item is None:
                    raise NotFoundError("Returned item not found on invoice")
                if req.quantity > inv_item.quantity:
                    raise AppException(
                        message=f"Return quantity ({req.quantity}) exceeds billed quantity ({inv_item.quantity}) for '{inv_item.description}'",
                        status_code=422,
                        code="invalid_return_quantity",
                    )
                item_ratio = req.quantity / inv_item.quantity
                line_taxable = q2(inv_item.taxable_amount * item_ratio)
                line_cgst = q2(inv_item.cgst_amount * item_ratio)
                line_sgst = q2(inv_item.sgst_amount * item_ratio)
                line_igst = q2(inv_item.igst_amount * item_ratio)
                line_tot = q2(line_taxable + line_cgst + line_sgst + line_igst)

                subtotal += line_taxable
                cgst += line_cgst
                sgst += line_sgst
                igst += line_igst
                target_total += line_tot
                if inv_item.product_id is not None:
                    restock_items.append((inv_item.product_id, req.quantity))

            subtotal = q2(subtotal)
            cgst = q2(cgst)
            sgst = q2(sgst)
            igst = q2(igst)
            target_total = q2(target_total)
            if target_total <= Decimal("0.00"):
                raise AppException(
                    message="Return total must be greater than ₹0.00",
                    status_code=422,
                    code="invalid_credit_note",
                )
            if target_total > max_creditable:
                raise AppException(
                    message=f"Credit note amount ({target_total}) exceeds remaining creditable amount ({max_creditable})",
                    status_code=422,
                    code="invalid_credit_note",
                )
        else:
            target_total = (
                q2(payload.amount) if payload.amount is not None else max_creditable
            )
            if target_total > max_creditable:
                raise AppException(
                    message=f"Credit note amount ({target_total}) exceeds remaining creditable amount ({max_creditable})",
                    status_code=422,
                    code="invalid_credit_note",
                )

            ratio = target_total / invoice.grand_total
            cgst = q2(invoice.cgst_total * ratio)
            sgst = q2(invoice.sgst_total * ratio)
            igst = q2(invoice.igst_total * ratio)
            subtotal = q2(target_total - cgst - sgst - igst)

        should_restock = (
            payload.return_reason_type == "customer_returned" and len(restock_items) > 0
        )
        reason_text = (payload.reason or "").strip() or (
            f"Sales Return ({payload.return_reason_type.replace('_', ' ').title()})"
            if payload.return_reason_type
            else "Credit Note"
        )

        cn_number = await self.billing.next_credit_note_number(
            tenant, datetime.now(timezone.utc).year
        )
        cn = CreditNote(
            business_id=tenant.business_id,
            invoice_id=invoice.id,
            credit_note_number=cn_number,
            reason=reason_text,
            return_reason_type=payload.return_reason_type,
            restocked=should_restock,
            subtotal=subtotal,
            cgst_total=cgst,
            sgst_total=sgst,
            igst_total=igst,
            total_amount=target_total,
            created_by=tenant.user_id,
        )
        self.db.add(cn)
        await self.db.flush()

        if should_restock:
            warehouse = await self.inventory.get_default_warehouse(tenant)
            if warehouse is not None:
                for prod_id, qty in restock_items:
                    bal = await self.inventory.get_or_create_balance_for_update(
                        tenant, product_id=prod_id, warehouse_id=warehouse.id
                    )
                    bal.quantity = bal.quantity + qty
                    await self.inventory.record_movement(
                        tenant,
                        product_id=prod_id,
                        warehouse_id=warehouse.id,
                        movement_type=MovementType.RETURN_IN,
                        quantity_delta=qty,
                        reference_type="credit_note",
                        reference_id=str(cn.id),
                        notes=f"Return ({cn.credit_note_number}) on {invoice.invoice_number}",
                    )

        new_balance = q2(invoice.balance_due - target_total)
        invoice.balance_due = max(Decimal("0.00"), new_balance)
        if invoice.balance_due == Decimal("0.00") and invoice.status != InvoiceStatus.PAID:
            invoice.status = InvoiceStatus.PAID

        je = await self.ledger.post_credit_note(tenant, cn, invoice)

        await self.audit.append(
            action="credit_note.issued",
            entity_type="credit_note",
            entity_id=str(cn.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "invoice_id": str(invoice.id),
                "credit_note_number": cn.credit_note_number,
                "total_amount": str(cn.total_amount),
                "journal_entry_id": str(je.id),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(cn)
        return CreditNoteResponse.model_validate(cn)

    async def _build_items_and_totals(
        self,
        *,
        tenant: TenantContext,
        business_gstin: Optional[str],
        place_of_supply: str,
        pricing_mode: PricingMode,
        items: List[InvoiceItemCreate],
    ) -> tuple[List[InvoiceItem], dict]:
        intra_state = GstTaxService.is_intra_state(business_gstin, place_of_supply)

        built: List[InvoiceItem] = []
        subtotal = Decimal("0.00")
        discount_total = Decimal("0.00")
        cgst_total = Decimal("0.00")
        sgst_total = Decimal("0.00")
        igst_total = Decimal("0.00")
        grand_total = Decimal("0.00")

        for item_in in items:
            hsn_sac = item_in.hsn_sac.strip() if item_in.hsn_sac else None
            if item_in.product_id is not None:
                product = await self.catalog.get_product(tenant, item_in.product_id)
                if product is None:
                    raise NotFoundError(f"Product {item_in.product_id} not found")
                if not hsn_sac:
                    hsn_sac = product.hsn_sac

            calc = GstTaxService.calculate_line(
                quantity=item_in.quantity,
                unit_price=item_in.unit_price,
                discount_amount=item_in.discount_amount,
                tax_rate=item_in.tax_rate,
                pricing_mode=pricing_mode,
                intra_state=intra_state,
            )

            # Ensure subtotal - discount_total == sum(taxable_amount) for both modes
            subtotal += q2(calc.taxable_amount + item_in.discount_amount)
            discount_total += q2(item_in.discount_amount)
            cgst_total += calc.cgst_amount
            sgst_total += calc.sgst_amount
            igst_total += calc.igst_amount
            grand_total += calc.line_total

            built.append(
                InvoiceItem(
                    product_id=item_in.product_id,
                    description=item_in.description.strip(),
                    hsn_sac=hsn_sac,
                    quantity=item_in.quantity,
                    unit_price=q2(item_in.unit_price),
                    discount_amount=q2(item_in.discount_amount),
                    taxable_amount=calc.taxable_amount,
                    tax_rate=q2(item_in.tax_rate),
                    cgst_amount=calc.cgst_amount,
                    sgst_amount=calc.sgst_amount,
                    igst_amount=calc.igst_amount,
                    line_total=calc.line_total,
                )
            )

        return built, {
            "subtotal": q2(subtotal),
            "discount_total": q2(discount_total),
            "cgst_total": q2(cgst_total),
            "sgst_total": q2(sgst_total),
            "igst_total": q2(igst_total),
            "grand_total": q2(grand_total),
        }

    @staticmethod
    def _to_invoice_response(invoice: Invoice) -> InvoiceResponse:
        return InvoiceResponse(
            id=invoice.id,
            business_id=invoice.business_id,
            branch_id=invoice.branch_id,
            sale_id=invoice.sale_id,
            customer_id=invoice.customer_id,
            customer_name=invoice.customer.name if invoice.customer else None,
            customer_gstin=invoice.customer.gstin if invoice.customer else None,
            invoice_number=invoice.invoice_number,
            invoice_date=invoice.invoice_date,
            due_date=invoice.due_date,
            place_of_supply_state=invoice.place_of_supply_state,
            pricing_mode=invoice.pricing_mode,
            status=invoice.status,
            subtotal=invoice.subtotal,
            discount_total=invoice.discount_total,
            cgst_total=invoice.cgst_total,
            sgst_total=invoice.sgst_total,
            igst_total=invoice.igst_total,
            grand_total=invoice.grand_total,
            amount_paid=invoice.amount_paid,
            balance_due=invoice.balance_due,
            notes=invoice.notes,
            finalized_at=invoice.finalized_at,
            created_by=invoice.created_by,
            created_at=invoice.created_at,
            items=[InvoiceItemResponse.model_validate(i) for i in invoice.items],
            payments=[PaymentResponse.model_validate(p) for p in invoice.payments],
            credit_notes=[
                CreditNoteResponse.model_validate(cn) for cn in invoice.credit_notes
            ],
        )
