from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.membership import MembershipRole
from app.schemas.billing import PaymentCreate, PaymentResponse
from app.schemas.finance import (
    AccountCreate,
    AccountResponse,
    ExpenseCreate,
    ExpenseResponse,
    FinancialReportSummary,
    JournalEntryResponse,
)
from app.services.billing_service import BillingService
from app.services.finance_service import FinanceService

router = APIRouter(tags=["Payments & Finance"])


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.post(
    "/payments",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_payment(
    payload: PaymentCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> PaymentResponse:
    request_id, ip_address = _request_meta(request)
    return await BillingService(db).record_payment(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )


@router.get("/payments", response_model=List[PaymentResponse])
async def list_payments(
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> List[PaymentResponse]:
    return await BillingService(db).list_payments(tenant)


@router.post(
    "/expenses",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_expense(
    payload: ExpenseCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> ExpenseResponse:
    request_id, ip_address = _request_meta(request)
    return await FinanceService(db).create_expense(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )


@router.get("/expenses", response_model=List[ExpenseResponse])
async def list_expenses(
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> List[ExpenseResponse]:
    return await FinanceService(db).list_expenses(tenant)


@router.get("/finance/accounts", response_model=List[AccountResponse])
async def list_accounts(
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> List[AccountResponse]:
    return await FinanceService(db).list_accounts(tenant)


@router.post(
    "/finance/accounts",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_account(
    payload: AccountCreate,
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> AccountResponse:
    return await FinanceService(db).create_account(tenant, payload)


@router.get("/finance/journal-entries", response_model=List[JournalEntryResponse])
async def list_journal_entries(
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> List[JournalEntryResponse]:
    return await FinanceService(db).list_journal_entries(tenant)


@router.get("/finance/reports/summary", response_model=FinancialReportSummary)
async def get_financial_report_summary(
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> FinancialReportSummary:
    return await FinanceService(db).get_report_summary(tenant)
