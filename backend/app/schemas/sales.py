from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.sales import PaymentMethod, SaleStatus
from app.schemas.billing import CreditNoteResponse


class SaleItemCreate(BaseModel):
    product_id: uuid.UUID
    quantity: Decimal = Field(..., gt=Decimal("0.000"), max_digits=12, decimal_places=3)
    unit_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    tax_rate: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("100.00"), max_digits=5, decimal_places=2)


class SaleCreate(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    branch_id: Optional[uuid.UUID] = None
    warehouse_id: Optional[uuid.UUID] = None
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    payment_method: PaymentMethod = PaymentMethod.CASH
    notes: Optional[str] = Field(default=None, max_length=500)
    items: List[SaleItemCreate] = Field(..., min_length=1)


class SaleItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    sku: str
    unit_symbol: str
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    tax_rate: Decimal
    line_total: Decimal


class RefundCreate(BaseModel):
    reason: str = Field(..., min_length=2, max_length=500)


class SaleReturnItemCreate(BaseModel):
    sale_item_id: Optional[uuid.UUID] = None
    product_id: Optional[uuid.UUID] = None
    quantity: Decimal = Field(
        ..., gt=Decimal("0.000"), max_digits=12, decimal_places=3
    )


class SaleReturnCreate(BaseModel):
    reason_category: Literal["customer_returned", "damaged", "expired"]
    notes: Optional[str] = Field(default=None, max_length=500)
    items: List[SaleReturnItemCreate] = Field(..., min_length=1)


class SaleReturnResponse(BaseModel):
    sale: "SaleResponse"
    credit_note: CreditNoteResponse
    restocked: bool


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    sale_id: uuid.UUID
    reason: str
    refund_amount: Decimal
    created_by: uuid.UUID
    created_at: datetime


class SaleResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    branch_id: uuid.UUID
    warehouse_id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    customer_name: Optional[str] = None
    sale_number: str
    status: SaleStatus
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    payment_method: PaymentMethod
    notes: Optional[str] = None
    created_by: uuid.UUID
    created_at: datetime
    items: List[SaleItemResponse] = Field(default_factory=list)
    refunds: List[RefundResponse] = Field(default_factory=list)
