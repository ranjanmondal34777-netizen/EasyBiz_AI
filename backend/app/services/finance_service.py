from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.billing import (
    CreditNote,
    Invoice,
    InvoicePaymentMethod,
    InvoiceStatus,
)
from app.models.finance import (
    Account,
    AccountType,
    Expense,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
)
from app.repositories.audit_repo import AuditRepository
from app.repositories.finance_repo import FinanceRepository
from app.repositories.sales_repo import SalesRepository
from app.schemas.finance import (
    AccountCreate,
    AccountResponse,
    CustomerKhataReceivableItem,
    ExpenseBreakdownItem,
    ExpenseCreate,
    ExpenseResponse,
    FinancialReportSummary,
    GstSummaryReport,
    JournalEntryResponse,
    JournalLineResponse,
    ProfitAndLossReport,
    ReceivableItem,
    ReceivablesReport,
    TrialBalanceCheck,
)
from app.services.ledger_service import LedgerService
from app.services.tax_service import q2


class FinanceService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.finance = FinanceRepository(db)
        self.sales = SalesRepository(db)
        self.ledger = LedgerService(db)
        self.audit = AuditRepository(db)

    # --- Accounts ---
    async def list_accounts(self, tenant: TenantContext) -> List[AccountResponse]:
        rows = await self.finance.list_accounts(tenant)
        return [AccountResponse.model_validate(a) for a in rows]

    async def create_account(
        self, tenant: TenantContext, payload: AccountCreate
    ) -> AccountResponse:
        existing = await self.finance.get_account_by_code(tenant, payload.code)
        if existing is not None:
            raise ConflictError(f"Account code '{payload.code}' already exists")

        account = Account(
            business_id=tenant.business_id,
            code=payload.code.strip(),
            name=payload.name.strip(),
            account_type=payload.account_type,
            is_system=False,
            is_active=True,
        )
        self.db.add(account)
        await self.db.commit()
        await self.db.refresh(account)
        return AccountResponse.model_validate(account)

    # --- Journal Entries ---
    async def list_journal_entries(
        self, tenant: TenantContext
    ) -> List[JournalEntryResponse]:
        entries = await self.finance.list_journal_entries(tenant)
        result: List[JournalEntryResponse] = []
        for je in entries:
            total_debit = sum(
                (ln.debit_amount for ln in je.lines), Decimal("0.00")
            )
            total_credit = sum(
                (ln.credit_amount for ln in je.lines), Decimal("0.00")
            )
            result.append(
                JournalEntryResponse(
                    id=je.id,
                    business_id=je.business_id,
                    entry_number=je.entry_number,
                    entry_date=je.entry_date,
                    status=je.status,
                    reference_type=je.reference_type,
                    reference_id=je.reference_id,
                    memo=je.memo,
                    created_by=je.created_by,
                    posted_at=je.posted_at,
                    created_at=je.created_at,
                    total_debit=q2(total_debit),
                    total_credit=q2(total_credit),
                    lines=[
                        JournalLineResponse(
                            id=ln.id,
                            account_id=ln.account_id,
                            account_code=ln.account.code,
                            account_name=ln.account.name,
                            debit_amount=ln.debit_amount,
                            credit_amount=ln.credit_amount,
                            description=ln.description,
                        )
                        for ln in je.lines
                    ],
                )
            )
        return result

    # --- Expenses ---
    async def list_expenses(self, tenant: TenantContext) -> List[ExpenseResponse]:
        rows = await self.finance.list_expenses(tenant)
        return [self._to_expense_response(e) for e in rows]

    async def create_expense(
        self,
        tenant: TenantContext,
        payload: ExpenseCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> ExpenseResponse:
        if payload.branch_id is not None:
            branch = await self.sales.get_branch(tenant, payload.branch_id)
        else:
            branch = await self.sales.get_default_branch(tenant)
        if branch is None:
            raise NotFoundError("Branch not found")

        if payload.expense_account_id is not None:
            exp_account = await self.finance.get_account(
                tenant, payload.expense_account_id
            )
        else:
            exp_account = await self.finance.get_account_by_code(tenant, "5002")
        if exp_account is None:
            raise NotFoundError("Expense account not found")

        if payload.paid_from_account_id is not None:
            paid_account = await self.finance.get_account(
                tenant, payload.paid_from_account_id
            )
        else:
            default_code = (
                "1001"
                if payload.payment_method == InvoicePaymentMethod.CASH
                else "1002"
            )
            paid_account = await self.finance.get_account_by_code(
                tenant, default_code
            )
        if paid_account is None:
            raise NotFoundError("Paid-from asset account not found")

        expense_date = payload.expense_date or datetime.now(timezone.utc).date()
        expense = Expense(
            business_id=tenant.business_id,
            branch_id=branch.id,
            expense_account_id=exp_account.id,
            paid_from_account_id=paid_account.id,
            vendor_name=payload.vendor_name.strip(),
            expense_date=expense_date,
            amount=q2(payload.amount),
            tax_amount=q2(payload.tax_amount),
            payment_method=payload.payment_method,
            reference_number=payload.reference_number.strip()
            if payload.reference_number
            else None,
            notes=payload.notes.strip() if payload.notes else None,
            created_by=tenant.user_id,
        )
        self.db.add(expense)
        await self.db.flush()

        je = await self.ledger.post_expense_recorded(tenant, expense)
        expense.journal_entry_id = je.id

        await self.audit.append(
            action="expense.recorded",
            entity_type="expense",
            entity_id=str(expense.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "vendor_name": expense.vendor_name,
                "amount": str(expense.amount),
                "journal_entry_id": str(je.id),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        loaded = await self.finance.get_expense(tenant, expense.id)
        assert loaded is not None
        return self._to_expense_response(loaded)

    # --- Reports ---
    async def get_report_summary(
        self, tenant: TenantContext
    ) -> FinancialReportSummary:
        # 1. Ledger aggregation for P&L and Trial Balance
        ledger_stmt = (
            select(
                Account.code,
                Account.account_type,
                func.coalesce(func.sum(JournalLine.debit_amount), Decimal("0.00")),
                func.coalesce(func.sum(JournalLine.credit_amount), Decimal("0.00")),
            )
            .join(JournalLine, JournalLine.account_id == Account.id)
            .join(JournalEntry, JournalLine.journal_entry_id == JournalEntry.id)
            .where(
                Account.business_id == tenant.business_id,
                JournalEntry.business_id == tenant.business_id,
                JournalEntry.status == JournalEntryStatus.POSTED,
            )
            .group_by(Account.code, Account.account_type)
        )
        ledger_rows = (await self.db.execute(ledger_stmt)).all()

        revenue = Decimal("0.00")
        cogs = Decimal("0.00")
        operating_expenses = Decimal("0.00")
        total_debits = Decimal("0.00")
        total_credits = Decimal("0.00")

        for code, acc_type, debits, credits in ledger_rows:
            d = Decimal(debits)
            c = Decimal(credits)
            total_debits += d
            total_credits += c

            if acc_type == AccountType.REVENUE:
                revenue += c - d
            elif acc_type == AccountType.EXPENSE:
                net_exp = d - c
                if code == "5001":
                    cogs += net_exp
                else:
                    operating_expenses += net_exp

        total_expenses = q2(cogs + operating_expenses)
        net_profit = q2(revenue - total_expenses)

        # 2. Receivables
        today = datetime.now(timezone.utc).date()
        open_inv_stmt = (
            select(Invoice)
            .where(
                Invoice.business_id == tenant.business_id,
                Invoice.status.in_(
                    [InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]
                ),
                Invoice.balance_due > Decimal("0.00"),
            )
            .order_by(Invoice.due_date.asc().nulls_last(), Invoice.invoice_date.asc())
        )
        open_invoices = (await self.db.execute(open_inv_stmt)).scalars().all()
        # Load customers cleanly via relationship or separate lookup
        from app.models.parties import Customer

        cust_ids = {inv.customer_id for inv in open_invoices if inv.customer_id}
        cust_names = {}
        if cust_ids:
            cust_rows = (
                await self.db.execute(
                    select(Customer.id, Customer.name).where(
                        Customer.id.in_(cust_ids),
                        Customer.business_id == tenant.business_id,
                    )
                )
            ).all()
            cust_names = {cid: cname for cid, cname in cust_rows}

        total_outstanding = Decimal("0.00")
        overdue_amount = Decimal("0.00")
        rec_items: List[ReceivableItem] = []

        for inv in open_invoices:
            is_overdue = bool(inv.due_date and inv.due_date < today)
            total_outstanding += inv.balance_due
            if is_overdue:
                overdue_amount += inv.balance_due
            rec_items.append(
                ReceivableItem(
                    invoice_id=inv.id,
                    invoice_number=inv.invoice_number or "DRAFT",
                    customer_name=cust_names.get(inv.customer_id)
                    if inv.customer_id
                    else "Walk-in",
                    invoice_date=inv.invoice_date,
                    due_date=inv.due_date,
                    grand_total=inv.grand_total,
                    amount_paid=inv.amount_paid,
                    balance_due=inv.balance_due,
                    is_overdue=is_overdue,
                )
            )

        # Aggregate customer Khata receivables (POS Credit balances + open GST invoices)
        all_custs = (
            await self.db.execute(
                select(Customer)
                .where(Customer.business_id == tenant.business_id)
                .order_by(Customer.name.asc())
            )
        ).scalars().all()

        invoice_due_by_cust: dict = {}
        for inv in open_invoices:
            if inv.customer_id:
                invoice_due_by_cust[inv.customer_id] = (
                    invoice_due_by_cust.get(inv.customer_id, Decimal("0.00"))
                    + inv.balance_due
                )

        khata_customers: List[CustomerKhataReceivableItem] = []
        for c in all_custs:
            pos_bal = q2(c.outstanding_balance or Decimal("0.00"))
            inv_bal = q2(invoice_due_by_cust.get(c.id, Decimal("0.00")))
            tot_bal = q2(pos_bal + inv_bal)
            total_outstanding += pos_bal
            if tot_bal > Decimal("0.00"):
                khata_customers.append(
                    CustomerKhataReceivableItem(
                        customer_id=c.id,
                        customer_name=c.name,
                        customer_phone=c.phone,
                        pos_credit_balance=pos_bal,
                        invoice_due_balance=inv_bal,
                        total_outstanding=tot_bal,
                    )
                )
        khata_customers.sort(key=lambda x: x.total_outstanding, reverse=True)

        # 3. Expense breakdown by category account
        exp_stmt = (
            select(
                Account.code,
                Account.name,
                func.coalesce(func.sum(Expense.amount), Decimal("0.00")),
            )
            .join(Account, Expense.expense_account_id == Account.id)
            .where(Expense.business_id == tenant.business_id)
            .group_by(Account.code, Account.name)
            .order_by(func.sum(Expense.amount).desc())
        )
        exp_rows = (await self.db.execute(exp_stmt)).all()
        expense_breakdown = [
            ExpenseBreakdownItem(
                account_code=code,
                account_name=name,
                total_amount=q2(Decimal(amt)),
            )
            for code, name, amt in exp_rows
        ]

        # 4. GST summary from finalized invoices and credit notes
        gst_inv_row = (
            await self.db.execute(
                select(
                    func.coalesce(
                        func.sum(Invoice.subtotal - Invoice.discount_total),
                        Decimal("0.00"),
                    ),
                    func.coalesce(func.sum(Invoice.cgst_total), Decimal("0.00")),
                    func.coalesce(func.sum(Invoice.sgst_total), Decimal("0.00")),
                    func.coalesce(func.sum(Invoice.igst_total), Decimal("0.00")),
                ).where(
                    Invoice.business_id == tenant.business_id,
                    Invoice.status.in_(
                        [
                            InvoiceStatus.ISSUED,
                            InvoiceStatus.PARTIALLY_PAID,
                            InvoiceStatus.PAID,
                        ]
                    ),
                )
            )
        ).one()

        cn_gst_row = (
            await self.db.execute(
                select(
                    func.coalesce(
                        func.sum(
                            CreditNote.cgst_total
                            + CreditNote.sgst_total
                            + CreditNote.igst_total
                        ),
                        Decimal("0.00"),
                    )
                ).where(CreditNote.business_id == tenant.business_id)
            )
        ).scalar_one()

        taxable_sales = q2(Decimal(gst_inv_row[0]))
        cgst_out = q2(Decimal(gst_inv_row[1]))
        sgst_out = q2(Decimal(gst_inv_row[2]))
        igst_out = q2(Decimal(gst_inv_row[3]))
        total_out_gst = q2(cgst_out + sgst_out + igst_out)
        cn_tax_rev = q2(Decimal(cn_gst_row))

        return FinancialReportSummary(
            profit_and_loss=ProfitAndLossReport(
                revenue=q2(revenue),
                cogs=q2(cogs),
                operating_expenses=q2(operating_expenses),
                total_expenses=total_expenses,
                net_profit=net_profit,
            ),
            receivables=ReceivablesReport(
                total_outstanding=q2(total_outstanding),
                overdue_amount=q2(overdue_amount),
                open_invoices_count=len(rec_items),
                items=rec_items,
                khata_customers=khata_customers,
            ),
            expense_breakdown=expense_breakdown,
            gst_summary=GstSummaryReport(
                taxable_sales=taxable_sales,
                cgst_output=cgst_out,
                sgst_output=sgst_out,
                igst_output=igst_out,
                total_output_gst=total_out_gst,
                credit_note_tax_reversed=cn_tax_rev,
                net_gst_liability=q2(total_out_gst - cn_tax_rev),
            ),
            trial_balance_check=TrialBalanceCheck(
                total_debits=q2(total_debits),
                total_credits=q2(total_credits),
                is_balanced=q2(total_debits) == q2(total_credits),
            ),
        )

    @staticmethod
    def _to_expense_response(expense: Expense) -> ExpenseResponse:
        return ExpenseResponse(
            id=expense.id,
            business_id=expense.business_id,
            branch_id=expense.branch_id,
            expense_account_id=expense.expense_account_id,
            expense_account_name=expense.expense_account.name,
            paid_from_account_id=expense.paid_from_account_id,
            paid_from_account_name=expense.paid_from_account.name,
            vendor_name=expense.vendor_name,
            expense_date=expense.expense_date,
            amount=expense.amount,
            tax_amount=expense.tax_amount,
            payment_method=expense.payment_method,
            reference_number=expense.reference_number,
            notes=expense.notes,
            journal_entry_id=expense.journal_entry_id,
            created_by=expense.created_by,
            created_at=expense.created_at,
        )
