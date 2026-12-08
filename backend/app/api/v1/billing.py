from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.billing import InvoiceStatus
from app.models.membership import MembershipRole
from app.schemas.billing import (
    CreditNoteCreate,
    CreditNoteResponse,
    InvoiceCreate,
    InvoiceResponse,
    InvoiceUpdate,
)
from app.services.billing_service import BillingService

router = APIRouter(prefix="/invoices", tags=["Billing & Invoices"])


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.post(
    "",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invoice(
    payload: InvoiceCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> InvoiceResponse:
    request_id, ip_address = _request_meta(request)
    return await BillingService(db).create_invoice(
        tenant, payload, request_id=request_id, ip_address=ip_address
    )


@router.get("", response_model=List[InvoiceResponse])
async def list_invoices(
    status_filter: Optional[InvoiceStatus] = Query(default=None, alias="status"),
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> List[InvoiceResponse]:
    return await BillingService(db).list_invoices(tenant, status=status_filter)


@router.get("/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: uuid.UUID,
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> InvoiceResponse:
    return await BillingService(db).get_invoice(tenant, invoice_id)


@router.patch("/{invoice_id}", response_model=InvoiceResponse)
async def update_draft_invoice(
    invoice_id: uuid.UUID,
    payload: InvoiceUpdate,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> InvoiceResponse:
    return await BillingService(db).update_draft_invoice(tenant, invoice_id, payload)


@router.delete(
    "/{invoice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_draft_invoice(
    invoice_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    request_id, ip_address = _request_meta(request)
    await BillingService(db).delete_draft_invoice(
        tenant, invoice_id, request_id=request_id, ip_address=ip_address
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{invoice_id}/finalize", response_model=InvoiceResponse)
async def finalize_invoice(
    invoice_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> InvoiceResponse:
    request_id, ip_address = _request_meta(request)
    return await BillingService(db).finalize_invoice(
        tenant, invoice_id, request_id=request_id, ip_address=ip_address
    )


@router.get("/{invoice_id}/pdf")
async def download_invoice_pdf(
    invoice_id: uuid.UUID,
    tenant: TenantContext = Depends(
        require_roles(
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.ACCOUNTANT,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    pdf_bytes, filename = await BillingService(db).render_invoice_pdf(
        tenant, invoice_id
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/{invoice_id}/credit-notes",
    response_model=CreditNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def issue_credit_note(
    invoice_id: uuid.UUID,
    payload: CreditNoteCreate,
    request: Request,
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> CreditNoteResponse:
    request_id, ip_address = _request_meta(request)
    return await BillingService(db).issue_credit_note(
        tenant, invoice_id, payload, request_id=request_id, ip_address=ip_address
    )
