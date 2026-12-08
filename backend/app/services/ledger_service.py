from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Dict, Iterable, Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.billing import CreditNote, Invoice, InvoicePaymentMethod, Payment
from app.models.finance import (
    Account,
    Expense,
    FinancialPeriod,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
)
from app.models.parties import CustomerPayment
from app.models.sales import PaymentMethod, Refund, Sale
from app.services.tax_service import q2


@dataclass(frozen=True)
class LedgerPostingLine:
    account_id: uuid.UUID
    debit_amount: Decimal = Decimal("0.00")
    credit_amount: Decimal = Decimal("0.00")
    description: Optional[str] = None


class LedgerService:
    """Controlled double-entry posting service enforcing Debits == Credits."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_system_accounts_by_code(
        self, tenant: TenantContext
    ) -> Dict[str, Account]:
        stmt = select(Account).where(
            Account.business_id == tenant.business_id,
            Account.is_active.is_(True),
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return {acc.code: acc for acc in rows}

    async def _require_account(
        self, accounts_by_code: Dict[str, Account], code: str
    ) -> Account:
        acc = accounts_by_code.get(code)
        if acc is None:
            raise NotFoundError(f"Required system account '{code}' not found")
        return acc

    async def _check_open_period(
        self, tenant: TenantContext, entry_date: date
    ) -> None:
        stmt = select(FinancialPeriod).where(
            FinancialPeriod.business_id == tenant.business_id,
            FinancialPeriod.start_date <= entry_date,
            FinancialPeriod.end_date >= entry_date,
        )
        period = (await self.db.execute(stmt)).scalar_one_or_none()
        if period is not None and period.is_closed:
            raise ConflictError(
                f"Financial period '{period.name}' is closed for {entry_date}"
            )

    async def _next_entry_number(
        self, tenant: TenantContext, entry_date: date
    ) -> str:
        count = (
            await self.db.execute(
                select(func.count(JournalEntry.id)).where(
                    JournalEntry.business_id == tenant.business_id
                )
            )
        ).scalar_one()
        return f"JE-{entry_date.year}-{int(count) + 1:05d}"

    async def post_entry(
        self,
        tenant: TenantContext,
        *,
        entry_date: date,
        memo: str,
        lines: Iterable[LedgerPostingLine],
        reference_type: Optional[str] = None,
        reference_id: Optional[str] = None,
    ) -> JournalEntry:
        line_list = [
            ln
            for ln in lines
            if q2(ln.debit_amount) > Decimal("0.00")
            or q2(ln.credit_amount) > Decimal("0.00")
        ]
        if len(line_list) < 2:
            raise AppException(
                message="A journal entry requires at least two non-zero lines",
                status_code=422,
                code="invalid_journal_entry",
            )

        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")
        for ln in line_list:
            d = q2(ln.debit_amount)
            c = q2(ln.credit_amount)
            if d < Decimal("0.00") or c < Decimal("0.00"):
                raise AppException(
                    message="Debit and credit amounts must be non-negative",
                    status_code=422,
                    code="invalid_journal_entry",
                )
            if d > Decimal("0.00") and c > Decimal("0.00"):
                raise AppException(
                    message="A single journal line cannot carry both debit and credit",
                    status_code=422,
                    code="invalid_journal_entry",
                )
            total_debit += d
            total_credit += c

        if q2(total_debit) != q2(total_credit) or q2(total_debit) <= Decimal("0.00"):
            raise AppException(
                message=f"Unbalanced journal entry: debits ({total_debit}) != credits ({total_credit})",
                status_code=422,
                code="unbalanced_journal_entry",
            )

        await self._check_open_period(tenant, entry_date)
        entry_number = await self._next_entry_number(tenant, entry_date)
        now = datetime.now(timezone.utc)

        entry = JournalEntry(
            business_id=tenant.business_id,
            entry_number=entry_number,
            entry_date=entry_date,
            status=JournalEntryStatus.POSTED,
            reference_type=reference_type,
            reference_id=reference_id,
            memo=memo,
            created_by=tenant.user_id,
            posted_at=now,
        )
        self.db.add(entry)
        await self.db.flush()

        for ln in line_list:
            self.db.add(
                JournalLine(
                    journal_entry_id=entry.id,
                    account_id=ln.account_id,
                    debit_amount=q2(ln.debit_amount),
                    credit_amount=q2(ln.credit_amount),
                    description=ln.description,
                )
            )
        await self.db.flush()
        return entry

    async def post_invoice_finalized(
        self, tenant: TenantContext, invoice: Invoice
    ) -> JournalEntry:
        accounts = await self.get_system_accounts_by_code(tenant)
        ar = await self._require_account(accounts, "1100")
        sales_rev = await self._require_account(accounts, "4001")
        out_cgst = await self._require_account(accounts, "2101")
        out_sgst = await self._require_account(accounts, "2102")
        out_igst = await self._require_account(accounts, "2103")

        net_revenue = q2(invoice.subtotal - invoice.discount_total)
        lines = [
            LedgerPostingLine(
                account_id=ar.id,
                debit_amount=invoice.grand_total,
                description=f"Receivable for {invoice.invoice_number}",
            ),
            LedgerPostingLine(
                account_id=sales_rev.id,
                credit_amount=net_revenue,
                description=f"Sales revenue for {invoice.invoice_number}",
            ),
        ]
        if invoice.cgst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_cgst.id,
                    credit_amount=invoice.cgst_total,
                    description=f"Output CGST on {invoice.invoice_number}",
                )
            )
        if invoice.sgst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_sgst.id,
                    credit_amount=invoice.sgst_total,
                    description=f"Output SGST on {invoice.invoice_number}",
                )
            )
        if invoice.igst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_igst.id,
                    credit_amount=invoice.igst_total,
                    description=f"Output IGST on {invoice.invoice_number}",
                )
            )

        return await self.post_entry(
            tenant,
            entry_date=invoice.invoice_date,
            memo=f"Invoice {invoice.invoice_number} issued",
            lines=lines,
            reference_type="invoice",
            reference_id=str(invoice.id),
        )

    async def post_payment_received(
        self, tenant: TenantContext, payment: Payment, invoice: Invoice
    ) -> JournalEntry:
        accounts = await self.get_system_accounts_by_code(tenant)
        cash_or_bank_code = (
            "1001" if payment.method == InvoicePaymentMethod.CASH else "1002"
        )
        cash_or_bank = await self._require_account(accounts, cash_or_bank_code)
        ar = await self._require_account(accounts, "1100")

        lines = [
            LedgerPostingLine(
                account_id=cash_or_bank.id,
                debit_amount=payment.amount,
                description=f"Payment received ({payment.method.value}) for {invoice.invoice_number}",
            ),
            LedgerPostingLine(
                account_id=ar.id,
                credit_amount=payment.amount,
                description=f"AR settled for {invoice.invoice_number}",
            ),
        ]
        return await self.post_entry(
            tenant,
            entry_date=payment.payment_date,
            memo=f"Payment for {invoice.invoice_number}",
            lines=lines,
            reference_type="payment",
            reference_id=str(payment.id),
        )

    async def post_expense_recorded(
        self, tenant: TenantContext, expense: Expense
    ) -> JournalEntry:
        lines = [
            LedgerPostingLine(
                account_id=expense.expense_account_id,
                debit_amount=expense.amount,
                description=f"Expense to {expense.vendor_name}",
            ),
            LedgerPostingLine(
                account_id=expense.paid_from_account_id,
                credit_amount=expense.amount,
                description=f"Paid via {expense.payment_method.value}",
            ),
        ]
        return await self.post_entry(
            tenant,
            entry_date=expense.expense_date,
            memo=f"Expense: {expense.vendor_name}",
            lines=lines,
            reference_type="expense",
            reference_id=str(expense.id),
        )

    async def post_credit_note(
        self, tenant: TenantContext, credit_note: CreditNote, invoice: Invoice
    ) -> JournalEntry:
        accounts = await self.get_system_accounts_by_code(tenant)
        ar = await self._require_account(accounts, "1100")
        sales_rev = await self._require_account(accounts, "4001")
        out_cgst = await self._require_account(accounts, "2101")
        out_sgst = await self._require_account(accounts, "2102")
        out_igst = await self._require_account(accounts, "2103")

        lines = [
            LedgerPostingLine(
                account_id=sales_rev.id,
                debit_amount=credit_note.subtotal,
                description=f"Revenue reversal {credit_note.credit_note_number}",
            ),
            LedgerPostingLine(
                account_id=ar.id,
                credit_amount=credit_note.total_amount,
                description=f"AR credit for {invoice.invoice_number}",
            ),
        ]
        if credit_note.cgst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_cgst.id,
                    debit_amount=credit_note.cgst_total,
                    description=f"CGST reversal {credit_note.credit_note_number}",
                )
            )
        if credit_note.sgst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_sgst.id,
                    debit_amount=credit_note.sgst_total,
                    description=f"SGST reversal {credit_note.credit_note_number}",
                )
            )
        if credit_note.igst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_igst.id,
                    debit_amount=credit_note.igst_total,
                    description=f"IGST reversal {credit_note.credit_note_number}",
                )
            )

        return await self.post_entry(
            tenant,
            entry_date=datetime.now(timezone.utc).date(),
            memo=f"Credit Note {credit_note.credit_note_number} for {invoice.invoice_number}",
            lines=lines,
            reference_type="credit_note",
            reference_id=str(credit_note.id),
        )

    async def post_sale_credit_note(
        self, tenant: TenantContext, credit_note: CreditNote, sale: Sale
    ) -> JournalEntry:
        accounts = await self.get_system_accounts_by_code(tenant)
        sales_rev = await self._require_account(accounts, "4001")
        out_cgst = await self._require_account(accounts, "2101")
        out_sgst = await self._require_account(accounts, "2102")
        out_igst = await self._require_account(accounts, "2103")

        if sale.payment_method == PaymentMethod.CREDIT:
            offset_code = "1100"
            offset_desc = f"AR Khata reduction for {sale.sale_number}"
        elif sale.payment_method == PaymentMethod.CASH:
            offset_code = "1001"
            offset_desc = f"Cash refund on {sale.sale_number}"
        else:
            offset_code = "1002"
            offset_desc = f"Bank/UPI refund on {sale.sale_number}"

        offset_account = await self._require_account(accounts, offset_code)

        lines = [
            LedgerPostingLine(
                account_id=sales_rev.id,
                debit_amount=credit_note.subtotal,
                description=f"Sales return reversal {credit_note.credit_note_number}",
            ),
            LedgerPostingLine(
                account_id=offset_account.id,
                credit_amount=credit_note.total_amount,
                description=offset_desc,
            ),
        ]
        if credit_note.cgst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_cgst.id,
                    debit_amount=credit_note.cgst_total,
                    description=f"CGST reversal {credit_note.credit_note_number}",
                )
            )
        if credit_note.sgst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_sgst.id,
                    debit_amount=credit_note.sgst_total,
                    description=f"SGST reversal {credit_note.credit_note_number}",
                )
            )
        if credit_note.igst_total > Decimal("0.00"):
            lines.append(
                LedgerPostingLine(
                    account_id=out_igst.id,
                    debit_amount=credit_note.igst_total,
                    description=f"IGST reversal {credit_note.credit_note_number}",
                )
            )

        return await self.post_entry(
            tenant,
            entry_date=datetime.now(timezone.utc).date(),
            memo=f"Credit Note {credit_note.credit_note_number} for POS {sale.sale_number}",
            lines=lines,
            reference_type="credit_note",
            reference_id=str(credit_note.id),
        )

    async def post_credit_sale_receivable(
        self, tenant: TenantContext, sale: Sale
    ) -> JournalEntry:
        accounts = await self.get_system_accounts_by_code(tenant)
        ar = await self._require_account(accounts, "1100")
        sales_rev = await self._require_account(accounts, "4001")
        out_cgst = await self._require_account(accounts, "2101")
        out_sgst = await self._require_account(accounts, "2102")

        net_revenue = q2(sale.total_amount - sale.tax_amount)
        lines = [
            LedgerPostingLine(
                account_id=ar.id,
                debit_amount=sale.total_amount,
                description=f"Credit Udhaar receivable for {sale.sale_number}",
            ),
            LedgerPostingLine(
                account_id=sales_rev.id,
                credit_amount=net_revenue,
                description=f"Credit sale revenue for {sale.sale_number}",
            ),
        ]
        if sale.tax_amount > Decimal("0.00"):
            cgst = q2(sale.tax_amount / Decimal("2"))
            sgst = q2(sale.tax_amount - cgst)
            if cgst > Decimal("0.00"):
                lines.append(
                    LedgerPostingLine(
                        account_id=out_cgst.id,
                        credit_amount=cgst,
                        description=f"Output CGST on {sale.sale_number}",
                    )
                )
            if sgst > Decimal("0.00"):
                lines.append(
                    LedgerPostingLine(
                        account_id=out_sgst.id,
                        credit_amount=sgst,
                        description=f"Output SGST on {sale.sale_number}",
                    )
                )

        return await self.post_entry(
            tenant,
            entry_date=sale.created_at.date() if sale.created_at else datetime.now(timezone.utc).date(),
            memo=f"POS Credit (Udhaar) {sale.sale_number}",
            lines=lines,
            reference_type="sale",
            reference_id=str(sale.id),
        )

    async def post_credit_sale_refund(
        self, tenant: TenantContext, sale: Sale, refund: Refund
    ) -> JournalEntry:
        accounts = await self.get_system_accounts_by_code(tenant)
        ar = await self._require_account(accounts, "1100")
        sales_rev = await self._require_account(accounts, "4001")
        out_cgst = await self._require_account(accounts, "2101")
        out_sgst = await self._require_account(accounts, "2102")

        net_revenue = q2(sale.total_amount - sale.tax_amount)
        lines = [
            LedgerPostingLine(
                account_id=sales_rev.id,
                debit_amount=net_revenue,
                description=f"Credit sale refund revenue reversal {sale.sale_number}",
            ),
            LedgerPostingLine(
                account_id=ar.id,
                credit_amount=sale.total_amount,
                description=f"AR credit for refunded Udhaar {sale.sale_number}",
            ),
        ]
        if sale.tax_amount > Decimal("0.00"):
            cgst = q2(sale.tax_amount / Decimal("2"))
            sgst = q2(sale.tax_amount - cgst)
            if cgst > Decimal("0.00"):
                lines.append(
                    LedgerPostingLine(
                        account_id=out_cgst.id,
                        debit_amount=cgst,
                        description=f"CGST reversal on refunded {sale.sale_number}",
                    )
                )
            if sgst > Decimal("0.00"):
                lines.append(
                    LedgerPostingLine(
                        account_id=out_sgst.id,
                        debit_amount=sgst,
                        description=f"SGST reversal on refunded {sale.sale_number}",
                    )
                )

        return await self.post_entry(
            tenant,
            entry_date=datetime.now(timezone.utc).date(),
            memo=f"Refund POS Credit {sale.sale_number}",
            lines=lines,
            reference_type="refund",
            reference_id=str(refund.id),
        )

    async def post_customer_payment_received(
        self,
        tenant: TenantContext,
        payment: CustomerPayment,
        *,
        customer_name: str,
    ) -> JournalEntry:
        accounts = await self.get_system_accounts_by_code(tenant)
        cash_or_bank_code = (
            "1001" if payment.payment_method == InvoicePaymentMethod.CASH else "1002"
        )
        cash_or_bank = await self._require_account(accounts, cash_or_bank_code)
        ar = await self._require_account(accounts, "1100")

        lines = [
            LedgerPostingLine(
                account_id=cash_or_bank.id,
                debit_amount=payment.amount,
                description=f"Khata payment ({payment.payment_method.value}) from {customer_name}",
            ),
            LedgerPostingLine(
                account_id=ar.id,
                credit_amount=payment.amount,
                description=f"Khata receivable settled for {customer_name}",
            ),
        ]
        return await self.post_entry(
            tenant,
            entry_date=payment.payment_date,
            memo=f"Khata Payment - {customer_name}",
            lines=lines,
            reference_type="customer_payment",
            reference_id=str(payment.id),
        )
