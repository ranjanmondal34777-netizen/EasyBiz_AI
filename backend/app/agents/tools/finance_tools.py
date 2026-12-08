from datetime import date
from decimal import Decimal
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompts.system_prompts import sanitize_untrusted_text
from app.agents.tools.base import ToolSpec
from app.core.tenant_context import TenantContext
from app.models.finance import (
    Account,
    AccountType,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
)
from app.models.membership import MembershipRole
from app.services.finance_service import FinanceService

FINANCE_ROLES = frozenset(
    {MembershipRole.OWNER, MembershipRole.MANAGER, MembershipRole.ACCOUNTANT}
)


class FinancialSummaryInput(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class ReceivablesInput(BaseModel):
    overdue_only: bool = False


class EmptyInput(BaseModel):
    pass


class RecentExpensesInput(BaseModel):
    limit: int = Field(default=15, ge=1, le=50)


async def get_financial_summary(
    tenant: TenantContext, db: AsyncSession, args: FinancialSummaryInput
) -> Dict[str, Any]:
    if args.start_date is None and args.end_date is None:
        summary = await FinanceService(db).get_report_summary(tenant)
        pnl = summary.profit_and_loss
        return {
            "period": "all_posted",
            "revenue_inr": str(pnl.revenue),
            "cogs_inr": str(pnl.cogs),
            "operating_expenses_inr": str(pnl.operating_expenses),
            "total_expenses_inr": str(pnl.total_expenses),
            "net_profit_inr": str(pnl.net_profit),
            "trial_balance_balanced": summary.trial_balance_check.is_balanced,
        }

    stmt = (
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
    if args.start_date:
        stmt = stmt.where(JournalEntry.entry_date >= args.start_date)
    if args.end_date:
        stmt = stmt.where(JournalEntry.entry_date <= args.end_date)

    rows = (await db.execute(stmt)).all()
    revenue = Decimal("0.00")
    cogs = Decimal("0.00")
    operating_expenses = Decimal("0.00")
    for code, acc_type, debits, credits in rows:
        d = Decimal(debits)
        c = Decimal(credits)
        if acc_type == AccountType.REVENUE:
            revenue += c - d
        elif acc_type == AccountType.EXPENSE:
            if code == "5001":
                cogs += d - c
            else:
                operating_expenses += d - c

    total_expenses = cogs + operating_expenses
    return {
        "period": f"{args.start_date or '...'} to {args.end_date or '...'}",
        "revenue_inr": f"{revenue:.2f}",
        "cogs_inr": f"{cogs:.2f}",
        "operating_expenses_inr": f"{operating_expenses:.2f}",
        "total_expenses_inr": f"{total_expenses:.2f}",
        "net_profit_inr": f"{(revenue - total_expenses):.2f}",
    }


async def get_outstanding_receivables(
    tenant: TenantContext, db: AsyncSession, args: ReceivablesInput
) -> Dict[str, Any]:
    summary = await FinanceService(db).get_report_summary(tenant)
    rec = summary.receivables
    items = rec.items
    if args.overdue_only:
        items = [i for i in items if i.is_overdue]
    return {
        "total_outstanding_inr": str(rec.total_outstanding),
        "overdue_amount_inr": str(rec.overdue_amount),
        "open_invoices_count": len(items),
        "invoices": [
            {
                "invoice_number": it.invoice_number,
                "customer_name": sanitize_untrusted_text(it.customer_name, 120),
                "invoice_date": it.invoice_date.isoformat(),
                "due_date": it.due_date.isoformat() if it.due_date else None,
                "grand_total_inr": str(it.grand_total),
                "balance_due_inr": str(it.balance_due),
                "is_overdue": it.is_overdue,
            }
            for it in items
        ],
    }


async def get_gst_tax_summary(
    tenant: TenantContext, db: AsyncSession, _args: EmptyInput
) -> Dict[str, Any]:
    summary = await FinanceService(db).get_report_summary(tenant)
    gst = summary.gst_summary
    return {
        "taxable_sales_inr": str(gst.taxable_sales),
        "cgst_output_inr": str(gst.cgst_output),
        "sgst_output_inr": str(gst.sgst_output),
        "igst_output_inr": str(gst.igst_output),
        "total_output_gst_inr": str(gst.total_output_gst),
        "credit_note_tax_reversed_inr": str(gst.credit_note_tax_reversed),
        "net_gst_liability_inr": str(gst.net_gst_liability),
    }


async def get_recent_expenses(
    tenant: TenantContext, db: AsyncSession, args: RecentExpensesInput
) -> Dict[str, Any]:
    rows = await FinanceService(db).list_expenses(tenant)
    sliced = rows[: args.limit]
    total = sum((e.amount for e in sliced), Decimal("0.00"))
    return {
        "count": len(sliced),
        "total_amount_inr": f"{total:.2f}",
        "expenses": [
            {
                "vendor_name": sanitize_untrusted_text(e.vendor_name, 140),
                "expense_date": e.expense_date.isoformat(),
                "account": sanitize_untrusted_text(e.expense_account_name, 80),
                "payment_method": e.payment_method.value,
                "amount_inr": str(e.amount),
                "notes": sanitize_untrusted_text(e.notes, 160),
            }
            for e in sliced
        ],
    }


FINANCE_TOOLS = (
    ToolSpec(
        name="get_financial_summary",
        agent_slug="finance_agent",
        description="Get P&L revenue, COGS, operating expenses, and net profit in INR.",
        allowed_roles=FINANCE_ROLES,
        input_schema=FinancialSummaryInput,
        handler=get_financial_summary,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_outstanding_receivables",
        agent_slug="finance_agent",
        description="Get unpaid and overdue customer invoices with balance due in INR.",
        allowed_roles=FINANCE_ROLES,
        input_schema=ReceivablesInput,
        handler=get_outstanding_receivables,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_gst_tax_summary",
        agent_slug="finance_agent",
        description="Get CGST, SGST, IGST output tax summary and net GST liability.",
        allowed_roles=FINANCE_ROLES,
        input_schema=EmptyInput,
        handler=get_gst_tax_summary,  # type: ignore[arg-type]
    ),
    ToolSpec(
        name="get_recent_expenses",
        agent_slug="finance_agent",
        description="Get recent recorded business expenses.",
        allowed_roles=FINANCE_ROLES,
        input_schema=RecentExpensesInput,
        handler=get_recent_expenses,  # type: ignore[arg-type]
    ),
)
