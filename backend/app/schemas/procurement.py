from datetime import datetime
from decimal import Decimal
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.procurement import PurchaseOrderStatus


class SupplierProductCreate(BaseModel):
    product_id: uuid.UUID
    supplier_sku: Optional[str] = Field(default=None, max_length=64)
    unit_cost: Decimal = Field(..., ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    lead_time_days: int = Field(default=3, ge=0, le=365)
    is_preferred: bool = False


class SupplierProductResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: str
    product_id: uuid.UUID
    product_name: str
    sku: str
    supplier_sku: Optional[str] = None
    unit_cost: Decimal
    lead_time_days: int
    is_preferred: bool
    created_at: datetime


class PurchaseOrderItemCreate(BaseModel):
    product_id: uuid.UUID
    quantity: Decimal = Field(..., gt=Decimal("0.000"), max_digits=12, decimal_places=3)
    unit_cost: Optional[Decimal] = Field(
        default=None, ge=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    tax_rate: Optional[Decimal] = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("100.00"), max_digits=5, decimal_places=2
    )


class PurchaseOrderCreate(BaseModel):
    supplier_id: uuid.UUID
    branch_id: Optional[uuid.UUID] = None
    warehouse_id: Optional[uuid.UUID] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
    items: List[PurchaseOrderItemCreate] = Field(..., min_length=1)


class PurchaseOrderItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    sku: str
    unit_symbol: str
    quantity: Decimal
    unit_cost: Decimal
    tax_rate: Decimal
    line_total: Decimal


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    branch_id: uuid.UUID
    warehouse_id: uuid.UUID
    warehouse_name: str
    supplier_id: uuid.UUID
    supplier_name: str
    po_number: str
    status: PurchaseOrderStatus
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    notes: Optional[str] = None
    approved_by: Optional[uuid.UUID] = None
    approved_at: Optional[datetime] = None
    created_by: uuid.UUID
    created_at: datetime
    items: List[PurchaseOrderItemResponse] = Field(default_factory=list)
