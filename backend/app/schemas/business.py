from datetime import datetime
import re
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.membership import MembershipRole

_GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")
_UPI_ID_PATTERN = re.compile(r"^[a-zA-Z0-9._-]{2,64}@[a-zA-Z0-9]{2,32}$")


def _validate_gstin_value(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip().upper()
    if not cleaned:
        return None
    if len(cleaned) != 15 or not _GSTIN_PATTERN.match(cleaned):
        raise ValueError("GSTIN must be a valid 15-character Indian GSTIN")
    return cleaned


def _validate_upi_id_value(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip().lower()
    if not cleaned:
        return None
    if not _UPI_ID_PATTERN.match(cleaned):
        raise ValueError("UPI ID must be in handle format (e.g. storename@okaxis)")
    return cleaned


class BusinessCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=180)
    business_type: str = Field(default="retail_grocery", min_length=2, max_length=64)
    gstin: Optional[str] = Field(default=None, max_length=15)
    upi_id: Optional[str] = Field(default=None, max_length=120)
    address: Optional[str] = Field(default=None, max_length=500)
    default_branch_name: str = Field(default="Main Branch", min_length=2, max_length=150)
    branch_address: Optional[str] = Field(default=None, max_length=500)

    @field_validator("gstin", mode="before")
    @classmethod
    def normalize_and_validate_gstin(cls, v: Optional[str]) -> Optional[str]:
        return _validate_gstin_value(v)

    @field_validator("upi_id", mode="before")
    @classmethod
    def normalize_and_validate_upi_id(cls, v: Optional[str]) -> Optional[str]:
        return _validate_upi_id_value(v)


class BusinessUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    business_type: Optional[str] = Field(default=None, min_length=2, max_length=64)
    gstin: Optional[str] = Field(default=None, max_length=15)
    upi_id: Optional[str] = Field(default=None, max_length=120)
    address: Optional[str] = Field(default=None, max_length=500)

    @field_validator("gstin", mode="before")
    @classmethod
    def normalize_and_validate_gstin(cls, v: Optional[str]) -> Optional[str]:
        return _validate_gstin_value(v)

    @field_validator("upi_id", mode="before")
    @classmethod
    def normalize_and_validate_upi_id(cls, v: Optional[str]) -> Optional[str]:
        return _validate_upi_id_value(v)


class BranchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    address: Optional[str] = None
    is_default: bool
    is_active: bool
    created_at: datetime


class BusinessSummaryResponse(BaseModel):
    id: uuid.UUID
    name: str
    business_type: str
    gstin: Optional[str] = None
    upi_id: Optional[str] = None
    address: Optional[str] = None
    currency: str
    timezone: str
    role: MembershipRole
    is_active: bool
    created_at: datetime


class BusinessDetailResponse(BusinessSummaryResponse):
    branches: List[BranchResponse] = Field(default_factory=list)


class StaffInviteRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=4, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=20)
    role: MembershipRole = Field(default=MembershipRole.CASHIER)

    @field_validator("role")
    @classmethod
    def validate_staff_role(cls, v: MembershipRole) -> MembershipRole:
        if v not in (MembershipRole.CASHIER, MembershipRole.MANAGER):
            raise ValueError("Staff role must be 'cashier' or 'manager'")
        return v


class StaffMemberResponse(BaseModel):
    membership_id: uuid.UUID
    user_id: uuid.UUID
    name: str
    email: EmailStr
    phone: Optional[str] = None
    role: MembershipRole
    is_active: bool
    created_at: datetime
