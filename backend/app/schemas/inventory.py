from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.inventory import MovementType


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    branch_id: uuid.UUID
    name: str
    is_default: bool
    is_active: bool


class StockBalanceResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    sku: str
    barcode: Optional[str] = None
    unit_symbol: str
    warehouse_id: uuid.UUID
    warehouse_name: str
    quantity: Decimal
    reorder_level: Decimal
    is_low_stock: bool
    updated_at: datetime


class StockMovementCreate(BaseModel):
    product_id: uuid.UUID
    warehouse_id: Optional[uuid.UUID] = None
    movement_type: Literal["opening_stock", "purchase_in", "adjustment"] = "adjustment"
    quantity_delta: Decimal = Field(..., max_digits=12, decimal_places=3)
    notes: str = Field(..., min_length=2, max_length=500)

    @field_validator("quantity_delta")
    @classmethod
    def non_zero_delta(cls, v: Decimal) -> Decimal:
        if v == Decimal("0"):
            raise ValueError("quantity_delta must be non-zero")
        return v


class StockWriteOffCreate(BaseModel):
    product_id: uuid.UUID
    warehouse_id: Optional[uuid.UUID] = None
    quantity: Decimal = Field(
        ..., gt=Decimal("0.000"), max_digits=12, decimal_places=3
    )
    reason: Literal["damaged", "expired", "shrinkage"]
    notes: Optional[str] = Field(default=None, max_length=500)


class StockMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    product_id: uuid.UUID
    warehouse_id: uuid.UUID
    movement_type: MovementType
    quantity_delta: Decimal
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    notes: Optional[str] = None
    created_by: uuid.UUID
    created_at: datetime


class StockWriteOffResponse(BaseModel):
    movement: StockMovementResponse
    expense_id: Optional[uuid.UUID] = None
    loss_amount: Decimal
    new_quantity: Decimal
