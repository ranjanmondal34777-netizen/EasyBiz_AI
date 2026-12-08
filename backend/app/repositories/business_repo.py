from datetime import date, datetime, timezone
from typing import List, Optional, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.tenant_context import TenantContext
from app.models.branch import Branch
from app.models.business import Business
from app.models.catalog import Unit
from app.models.finance import Account, AccountType, FinancialPeriod
from app.models.inventory import Warehouse
from app.models.membership import Membership, MembershipRole
from app.models.user import User

DEFAULT_UNITS = (
    ("Piece", "pcs"),
    ("Kilogram", "kg"),
    ("Gram", "g"),
    ("Litre", "l"),
    ("Pack", "pack"),
)

DEFAULT_ACCOUNTS = (
    ("1001", "Cash in Hand", AccountType.ASSET),
    ("1002", "Bank Account", AccountType.ASSET),
    ("1100", "Accounts Receivable", AccountType.ASSET),
    ("1200", "Inventory Asset", AccountType.ASSET),
    ("2001", "Accounts Payable", AccountType.LIABILITY),
    ("2101", "Output CGST", AccountType.LIABILITY),
    ("2102", "Output SGST", AccountType.LIABILITY),
    ("2103", "Output IGST", AccountType.LIABILITY),
    ("3001", "Owner's Equity", AccountType.EQUITY),
    ("4001", "Sales Revenue", AccountType.REVENUE),
    ("5001", "Cost of Goods Sold", AccountType.EXPENSE),
    ("5002", "Operating Expenses", AccountType.EXPENSE),
)


def _current_indian_fy(today: date) -> tuple[str, date, date]:
    fy_start_year = today.year if today.month >= 4 else today.year - 1
    fy_end_year = fy_start_year + 1
    return (
        f"FY {fy_start_year}-{str(fy_end_year)[-2:]}",
        date(fy_start_year, 4, 1),
        date(fy_end_year, 3, 31),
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
        upi_id: Optional[str] = None,
    ) -> Tuple[Business, Branch, Membership]:
        business = Business(
            name=name.strip(),
            business_type=business_type.strip(),
            gstin=gstin,
            upi_id=upi_id,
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

        for code, acct_name, acct_type in DEFAULT_ACCOUNTS:
            self.db.add(
                Account(
                    business_id=business.id,
                    code=code,
                    name=acct_name,
                    account_type=acct_type,
                    is_system=True,
                    is_active=True,
                )
            )

        fy_name, fy_start, fy_end = _current_indian_fy(
            datetime.now(timezone.utc).date()
        )
        self.db.add(
            FinancialPeriod(
                business_id=business.id,
                name=fy_name,
                start_date=fy_start,
                end_date=fy_end,
                is_closed=False,
            )
        )

        await self.db.flush()

        return business, branch, membership

    async def list_staff(
        self, business_id: uuid.UUID
    ) -> List[Tuple[Membership, User]]:
        stmt = (
            select(Membership, User)
            .join(User, Membership.user_id == User.id)
            .where(Membership.business_id == business_id)
            .order_by(Membership.is_active.desc(), Membership.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.all())

    async def get_membership_by_id(
        self, business_id: uuid.UUID, membership_id: uuid.UUID
    ) -> Optional[Membership]:
        stmt = select(Membership).where(
            Membership.id == membership_id,
            Membership.business_id == business_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_membership_by_user(
        self, business_id: uuid.UUID, user_id: uuid.UUID
    ) -> Optional[Membership]:
        stmt = select(Membership).where(
            Membership.business_id == business_id,
            Membership.user_id == user_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
