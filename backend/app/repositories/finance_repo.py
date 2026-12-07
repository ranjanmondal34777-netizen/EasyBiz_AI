from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.tenant_context import TenantContext
from app.models.finance import Account, Expense, JournalEntry, JournalLine


class FinanceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_accounts(self, tenant: TenantContext) -> List[Account]:
        stmt = (
            select(Account)
            .where(
                Account.business_id == tenant.business_id,
                Account.is_active.is_(True),
            )
            .order_by(Account.code.asc())
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_account(
        self, tenant: TenantContext, account_id: uuid.UUID
    ) -> Optional[Account]:
        stmt = select(Account).where(
            Account.id == account_id,
            Account.business_id == tenant.business_id,
            Account.is_active.is_(True),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_account_by_code(
        self, tenant: TenantContext, code: str
    ) -> Optional[Account]:
        stmt = select(Account).where(
            Account.business_id == tenant.business_id,
            Account.code == code.strip(),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_journal_entries(
        self, tenant: TenantContext, *, limit: int = 100
    ) -> List[JournalEntry]:
        stmt = (
            select(JournalEntry)
            .options(
                selectinload(JournalEntry.lines).selectinload(JournalLine.account)
            )
            .where(JournalEntry.business_id == tenant.business_id)
            .order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc())
            .limit(limit)
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def list_expenses(
        self, tenant: TenantContext, *, limit: int = 100
    ) -> List[Expense]:
        stmt = (
            select(Expense)
            .options(
                selectinload(Expense.expense_account),
                selectinload(Expense.paid_from_account),
            )
            .where(Expense.business_id == tenant.business_id)
            .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
            .limit(limit)
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_expense(
        self, tenant: TenantContext, expense_id: uuid.UUID
    ) -> Optional[Expense]:
        stmt = (
            select(Expense)
            .options(
                selectinload(Expense.expense_account),
                selectinload(Expense.paid_from_account),
            )
            .where(
                Expense.id == expense_id,
                Expense.business_id == tenant.business_id,
            )
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()
