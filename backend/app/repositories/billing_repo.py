from typing import List, Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.tenant_context import TenantContext
from app.models.billing import CreditNote, Invoice, InvoiceStatus, Payment


class BillingRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_invoices(
        self,
        tenant: TenantContext,
        *,
        status: Optional[InvoiceStatus] = None,
        limit: int = 100,
    ) -> List[Invoice]:
        stmt = (
            select(Invoice)
            .options(
                selectinload(Invoice.customer),
                selectinload(Invoice.items),
                selectinload(Invoice.payments),
                selectinload(Invoice.credit_notes),
            )
            .where(Invoice.business_id == tenant.business_id)
        )
        if status is not None:
            stmt = stmt.where(Invoice.status == status)
        stmt = stmt.order_by(Invoice.created_at.desc()).limit(limit)
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_invoice(
        self,
        tenant: TenantContext,
        invoice_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Optional[Invoice]:
        stmt = (
            select(Invoice)
            .options(
                selectinload(Invoice.customer),
                selectinload(Invoice.items),
                selectinload(Invoice.payments),
                selectinload(Invoice.credit_notes),
            )
            .where(
                Invoice.id == invoice_id,
                Invoice.business_id == tenant.business_id,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        stmt = stmt.execution_options(populate_existing=True)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def next_invoice_number(self, tenant: TenantContext, year: int) -> str:
        count = (
            await self.db.execute(
                select(func.count(Invoice.id)).where(
                    Invoice.business_id == tenant.business_id,
                    Invoice.invoice_number.is_not(None),
                )
            )
        ).scalar_one()
        return f"INV-{year}-{int(count) + 1:04d}"

    async def next_credit_note_number(
        self, tenant: TenantContext, year: int
    ) -> str:
        count = (
            await self.db.execute(
                select(func.count(CreditNote.id)).where(
                    CreditNote.business_id == tenant.business_id
                )
            )
        ).scalar_one()
        return f"CN-{year}-{int(count) + 1:04d}"

    async def list_payments(
        self, tenant: TenantContext, *, limit: int = 100
    ) -> List[Payment]:
        stmt = (
            select(Payment)
            .where(Payment.business_id == tenant.business_id)
            .order_by(Payment.payment_date.desc(), Payment.created_at.desc())
            .limit(limit)
        )
        return list((await self.db.execute(stmt)).scalars().all())
