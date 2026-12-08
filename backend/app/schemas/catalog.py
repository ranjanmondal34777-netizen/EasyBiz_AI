from datetime import date, datetime
from decimal import Decimal
from typing import Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    description: Optional[str] = None
    created_at: datetime


class UnitCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    symbol: str = Field(..., min_length=1, max_length=16)


class UnitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    symbol: str
    created_at: datetime


class ProductCreate(BaseModel):
    category_id: Optional[uuid.UUID] = None
    unit_id: Optional[uuid.UUID] = None
    sku: str = Field(..., min_length=1, max_length=64)
    barcode: Optional[str] = Field(default=None, max_length=64)
    hsn_sac: Optional[str] = Field(default=None, max_length=16)
    batch_number: Optional[str] = Field(default=None, max_length=64)
    expiry_date: Optional[date] = None
    name: str = Field(..., min_length=1, max_length=180)
    description: Optional[str] = Field(default=None, max_length=1000)
    cost_price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    selling_price: Decimal = Field(..., ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    tax_rate: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("100.00"), max_digits=5, decimal_places=2)
    reorder_level: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0.000"), max_digits=12, decimal_places=3)
    opening_stock: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0.000"), max_digits=12, decimal_places=3)
    warehouse_id: Optional[uuid.UUID] = None


class ProductUpdate(BaseModel):
    category_id: Optional[uuid.UUID] = None
    unit_id: Optional[uuid.UUID] = None
    sku: Optional[str] = Field(default=None, min_length=1, max_length=64)
    barcode: Optional[str] = Field(default=None, max_length=64)
    hsn_sac: Optional[str] = Field(default=None, max_length=16)
    batch_number: Optional[str] = Field(default=None, max_length=64)
    expiry_date: Optional[date] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=180)
    description: Optional[str] = Field(default=None, max_length=1000)
    cost_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    selling_price: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), max_digits=12, decimal_places=2)
    tax_rate: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("100.00"), max_digits=5, decimal_places=2)
    reorder_level: Optional[Decimal] = Field(default=None, ge=Decimal("0.000"), max_digits=12, decimal_places=3)
    is_active: Optional[bool] = None


class ProductResponse(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    category_id: Optional[uuid.UUID] = None
    category_name: Optional[str] = None
    unit_id: uuid.UUID
    unit_symbol: str
    sku: str
    barcode: Optional[str] = None
    hsn_sac: Optional[str] = None
    batch_number: Optional[str] = None
    expiry_date: Optional[date] = None
    days_to_expiry: Optional[int] = None
    is_expired: bool = False
    is_expiring_soon: bool = False
    name: str
    description: Optional[str] = None
    cost_price: Decimal
    selling_price: Decimal
    tax_rate: Decimal
    reorder_level: Decimal
    current_stock: Decimal
    is_low_stock: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
