from typing import List, Optional, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.tenant_context import TenantContext
from app.models.branch import Branch
from app.models.business import Business
from app.models.catalog import Unit
from app.models.inventory import Warehouse
from app.models.membership import Membership, MembershipRole

DEFAULT_UNITS = (
    ("Piece", "pcs"),
    ("Kilogram", "kg"),
    ("Gram", "g"),
    ("Litre", "l"),
    ("Pack", "pack"),
)


class BusinessRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_for_user(
        self, user_id: uuid.UUID
    ) -> List[Tuple[Business, MembershipRole]]:
        stmt = (
            select(Business, Membership.role)
            .join(Membership, Membership.business_id == Business.id)
            .where(
                Membership.user_id == user_id,
                Membership.is_active.is_(True),
                Business.is_active.is_(True),
            )
            .order_by(Business.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.all())

    async def get_for_tenant(self, tenant: TenantContext) -> Optional[Business]:
        stmt = (
            select(Business)
            .options(selectinload(Business.branches))
            .where(
                Business.id == tenant.business_id,
                Business.is_active.is_(True),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_with_default_branch_and_owner(
        self,
        *,
        owner_user_id: uuid.UUID,
        name: str,
        business_type: str,
        gstin: Optional[str],
        address: Optional[str],
        default_branch_name: str,
        branch_address: Optional[str],
    ) -> Tuple[Business, Branch, Membership]:
        business = Business(
            name=name.strip(),
            business_type=business_type.strip(),
            gstin=gstin,
            address=address.strip() if address else None,
            currency="INR",
            timezone="Asia/Kolkata",
        )
        self.db.add(business)
        await self.db.flush()

        branch = Branch(
            business_id=business.id,
            name=default_branch_name.strip(),
            address=(branch_address or address or "").strip() or None,
            is_default=True,
        )
        self.db.add(branch)
        await self.db.flush()

        membership = Membership(
            user_id=owner_user_id,
            business_id=business.id,
            role=MembershipRole.OWNER,
            is_active=True,
        )
        self.db.add(membership)

        warehouse = Warehouse(
            business_id=business.id,
            branch_id=branch.id,
            name=f"{branch.name} Warehouse",
            is_default=True,
            is_active=True,
        )
        self.db.add(warehouse)

        for unit_name, unit_symbol in DEFAULT_UNITS:
            self.db.add(
                Unit(
                    business_id=business.id,
                    name=unit_name,
                    symbol=unit_symbol,
                )
            )

        await self.db.flush()

        return business, branch, membership
