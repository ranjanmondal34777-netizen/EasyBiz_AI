from datetime import date, datetime
from decimal import Decimal
import re
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.billing import InvoicePaymentMethod

_GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")


def _validate_optional_gstin(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip().upper()
    if not cleaned:
        return None
    if len(cleaned) != 15 or not _GSTIN_PATTERN.match(cleaned):
        raise ValueError("GSTIN must be a valid 15-character Indian GSTIN")
    return cleaned


class CustomerAddressCreate(BaseModel):
    label: str = Field(default="Default", min_length=1, max_length=64)
    line1: str = Field(..., min_length=2, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    postal_code: Optional[str] = Field(default=None, max_length=20)


class CustomerAddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    label: str
    line1: str
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None


class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[EmailStr] = None
    gstin: Optional[str] = Field(default=None, max_length=15)
    notes: Optional[str] = Field(default=None, max_length=1000)
    addresses: List[CustomerAddressCreate] = Field(default_factory=list)

    @field_validator("gstin", mode="before")
    @classmethod
    def check_gstin(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_gstin(v)


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[EmailStr] = None
    gstin: Optional[str] = Field(default=None, max_length=15)
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("gstin", mode="before")
    @classmethod
    def check_gstin(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_gstin(v)


class CustomerPurchaseSummary(BaseModel):
    total_orders: int
    completed_orders: int
    total_spent: Decimal
    last_purchase_at: Optional[datetime] = None


class CustomerSaleHistoryItem(BaseModel):
    id: uuid.UUID
    sale_number: str
    status: str
    total_amount: Decimal
    payment_method: str
    created_at: datetime


class CustomerPaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    payment_method: InvoicePaymentMethod = InvoicePaymentMethod.CASH
    payment_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class CustomerPaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    customer_id: uuid.UUID
    amount: Decimal
    payment_method: InvoicePaymentMethod
    payment_date: date
    notes: Optional[str] = None
    journal_entry_id: Optional[uuid.UUID] = None
    created_at: datetime


class CustomerKhataEntry(BaseModel):
    id: str
    entry_type: str  # "credit_sale" | "invoice" | "payment"
    reference_number: str
    amount: Decimal
    payment_method: str
    notes: Optional[str] = None
    occurred_at: datetime


class CustomerKhataSummary(BaseModel):
    total_credit_given: Decimal = Decimal("0.00")
    total_paid: Decimal = Decimal("0.00")
    pos_credit_balance: Decimal = Decimal("0.00")
    invoice_due_balance: Decimal = Decimal("0.00")
    outstanding_balance: Decimal = Decimal("0.00")


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    gstin: Optional[str] = None
    notes: Optional[str] = None
    outstanding_balance: Decimal = Decimal("0.00")
    created_at: datetime


class CustomerDetailResponse(CustomerResponse):
    addresses: List[CustomerAddressResponse] = Field(default_factory=list)
    purchase_summary: CustomerPurchaseSummary
    recent_sales: List[CustomerSaleHistoryItem] = Field(default_factory=list)
    khata_summary: CustomerKhataSummary
    khata_entries: List[CustomerKhataEntry] = Field(default_factory=list)
    payments: List[CustomerPaymentResponse] = Field(default_factory=list)


class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=180)
    contact_person: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[EmailStr] = None
    gstin: Optional[str] = Field(default=None, max_length=15)
    address: Optional[str] = Field(default=None, max_length=500)

    @field_validator("gstin", mode="before")
    @classmethod
    def check_gstin(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_gstin(v)


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=180)
    contact_person: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    email: Optional[EmailStr] = None
    gstin: Optional[str] = Field(default=None, max_length=15)
    address: Optional[str] = Field(default=None, max_length=500)

    @field_validator("gstin", mode="before")
    @classmethod
    def check_gstin(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_gstin(v)


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    gstin: Optional[str] = None
    address: Optional[str] = None
    created_at: datetime
