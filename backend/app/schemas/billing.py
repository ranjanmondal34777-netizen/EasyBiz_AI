from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.billing import (
    InvoicePaymentMethod,
    InvoiceStatus,
    PricingMode,
)


class InvoiceItemCreate(BaseModel):
    product_id: Optional[uuid.UUID] = None
    description: str = Field(..., min_length=1, max_length=255)
    hsn_sac: Optional[str] = Field(default=None, max_length=16)
    quantity: Decimal = Field(..., gt=Decimal("0.000"), max_digits=12, decimal_places=3)
    unit_price: Decimal = Field(..., ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    discount_amount: Decimal = Field(
        default=Decimal("0.00"), ge=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    tax_rate: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0.00"),
        le=Decimal("100.00"),
        max_digits=5,
        decimal_places=2,
    )


class InvoiceCreate(BaseModel):
    sale_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    branch_id: Optional[uuid.UUID] = None
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    place_of_supply_state: Optional[str] = Field(default=None, min_length=2, max_length=8)
    pricing_mode: PricingMode = PricingMode.TAX_EXCLUSIVE
    notes: Optional[str] = Field(default=None, max_length=1000)
    items: List[InvoiceItemCreate] = Field(default_factory=list)

    @field_validator("place_of_supply_state", mode="before")
    @classmethod
    def normalize_state(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().upper()
        return cleaned or None

    @model_validator(mode="after")
    def require_items_or_sale(self) -> "InvoiceCreate":
        if not self.sale_id and len(self.items) == 0:
            raise ValueError("Either sale_id or at least one invoice item is required")
        return self


class InvoiceUpdate(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    place_of_supply_state: Optional[str] = Field(default=None, min_length=2, max_length=8)
    pricing_mode: Optional[PricingMode] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
    items: Optional[List[InvoiceItemCreate]] = None

    @field_validator("place_of_supply_state", mode="before")
    @classmethod
    def normalize_state(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip().upper()
        return cleaned or None


class InvoiceItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: Optional[uuid.UUID] = None
    description: str
    hsn_sac: Optional[str] = None
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    tax_rate: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    line_total: Decimal


class PaymentCreate(BaseModel):
    invoice_id: uuid.UUID
    payment_date: Optional[date] = None
    amount: Decimal = Field(..., gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    method: InvoicePaymentMethod = InvoicePaymentMethod.UPI
    reference_number: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=500)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    invoice_id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    payment_date: date
    amount: Decimal
    method: InvoicePaymentMethod
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    created_by: uuid.UUID
    created_at: datetime


class CreditNoteReturnItemCreate(BaseModel):
    invoice_item_id: Optional[uuid.UUID] = None
    product_id: Optional[uuid.UUID] = None
    quantity: Decimal = Field(
        ..., gt=Decimal("0.000"), max_digits=12, decimal_places=3
    )


class CreditNoteCreate(BaseModel):
    reason: Optional[str] = Field(default=None, min_length=2, max_length=500)
    return_reason_type: Optional[
        Literal["customer_returned", "damaged", "expired"]
    ] = None
    amount: Optional[Decimal] = Field(
        default=None, gt=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    items: Optional[List[CreditNoteReturnItemCreate]] = None


class CreditNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    invoice_id: Optional[uuid.UUID] = None
    sale_id: Optional[uuid.UUID] = None
    credit_note_number: str
    reason: str
    return_reason_type: Optional[str] = None
    restocked: bool = False
    subtotal: Decimal
    cgst_total: Decimal
    sgst_total: Decimal
    igst_total: Decimal
    total_amount: Decimal
    created_by: uuid.UUID
    created_at: datetime


class InvoiceResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    branch_id: uuid.UUID
    sale_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    customer_name: Optional[str] = None
    customer_gstin: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: date
    due_date: Optional[date] = None
    place_of_supply_state: str
    pricing_mode: PricingMode
    status: InvoiceStatus
    subtotal: Decimal
    discount_total: Decimal
    cgst_total: Decimal
    sgst_total: Decimal
    igst_total: Decimal
    grand_total: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    notes: Optional[str] = None
    finalized_at: Optional[datetime] = None
    created_by: uuid.UUID
    created_at: datetime
    items: List[InvoiceItemResponse] = Field(default_factory=list)
    payments: List[PaymentResponse] = Field(default_factory=list)
    credit_notes: List[CreditNoteResponse] = Field(default_factory=list)
