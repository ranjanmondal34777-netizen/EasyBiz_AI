from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.billing import InvoicePaymentMethod
from app.models.finance import AccountType, JournalEntryStatus


class AccountCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=2, max_length=120)
    account_type: AccountType


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    code: str
    name: str
    account_type: AccountType
    is_system: bool
    is_active: bool
    created_at: datetime


class JournalLineResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    account_code: str
    account_name: str
    debit_amount: Decimal
    credit_amount: Decimal
    description: Optional[str] = None


class JournalEntryResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    entry_number: str
    entry_date: date
    status: JournalEntryStatus
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    memo: str
    created_by: uuid.UUID
    posted_at: Optional[datetime] = None
    created_at: datetime
    total_debit: Decimal
    total_credit: Decimal
    lines: List[JournalLineResponse] = Field(default_factory=list)


class ExpenseCreate(BaseModel):
    branch_id: Optional[uuid.UUID] = None
    expense_account_id: Optional[uuid.UUID] = None
    paid_from_account_id: Optional[uuid.UUID] = None
    vendor_name: str = Field(..., min_length=1, max_length=180)
    expense_date: Optional[date] = None
    amount: Decimal = Field(..., gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    tax_amount: Decimal = Field(
        default=Decimal("0.00"), ge=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    payment_method: InvoicePaymentMethod = InvoicePaymentMethod.UPI
    reference_number: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=500)


class ExpenseResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    branch_id: uuid.UUID
    expense_account_id: uuid.UUID
    expense_account_name: str
    paid_from_account_id: uuid.UUID
    paid_from_account_name: str
    vendor_name: str
    expense_date: date
    amount: Decimal
    tax_amount: Decimal
    payment_method: InvoicePaymentMethod
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    journal_entry_id: Optional[uuid.UUID] = None
    created_by: uuid.UUID
    created_at: datetime


class ProfitAndLossReport(BaseModel):
    revenue: Decimal
    cogs: Decimal
    operating_expenses: Decimal
    total_expenses: Decimal
    net_profit: Decimal


class ReceivableItem(BaseModel):
    invoice_id: uuid.UUID
    invoice_number: str
    customer_name: Optional[str] = None
    invoice_date: date
    due_date: Optional[date] = None
    grand_total: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    is_overdue: bool


class CustomerKhataReceivableItem(BaseModel):
    customer_id: uuid.UUID
    customer_name: str
    customer_phone: Optional[str] = None
    pos_credit_balance: Decimal
    invoice_due_balance: Decimal
    total_outstanding: Decimal


class ReceivablesReport(BaseModel):
    total_outstanding: Decimal
    overdue_amount: Decimal
    open_invoices_count: int
    items: List[ReceivableItem] = Field(default_factory=list)
    khata_customers: List[CustomerKhataReceivableItem] = Field(default_factory=list)


class ExpenseBreakdownItem(BaseModel):
    account_code: str
    account_name: str
    total_amount: Decimal


class GstSummaryReport(BaseModel):
    taxable_sales: Decimal
    cgst_output: Decimal
    sgst_output: Decimal
    igst_output: Decimal
    total_output_gst: Decimal
    credit_note_tax_reversed: Decimal
    net_gst_liability: Decimal


class TrialBalanceCheck(BaseModel):
    total_debits: Decimal
    total_credits: Decimal
    is_balanced: bool


class FinancialReportSummary(BaseModel):
    profit_and_loss: ProfitAndLossReport
    receivables: ReceivablesReport
    expense_breakdown: List[ExpenseBreakdownItem] = Field(default_factory=list)
    gst_summary: GstSummaryReport
    trial_balance_check: TrialBalanceCheck
