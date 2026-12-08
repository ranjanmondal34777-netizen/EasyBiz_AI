from typing import List, Optional
import uuid

from fastapi import APIRouter, Body, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.models.agents import ApprovalStatus
from app.models.membership import MembershipRole
from app.schemas.approvals import (
    ApprovalDecisionRequest,
    ApprovalResponse,
    NotificationEventResponse,
)
from app.services.approval_service import ApprovalService

router = APIRouter(prefix="/approvals", tags=["Approvals"])


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.get("", response_model=List[ApprovalResponse])
async def list_approvals(
    status_filter: Optional[ApprovalStatus] = Query(default=None, alias="status"),
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> List[ApprovalResponse]:
    return await ApprovalService(db).list_approvals(tenant, status=status_filter)


@router.get("/notifications", response_model=List[NotificationEventResponse])
async def list_notifications(
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> List[NotificationEventResponse]:
    return await ApprovalService(db).list_notifications(tenant)


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve_proposal(
    approval_id: uuid.UUID,
    request: Request,
    payload: Optional[ApprovalDecisionRequest] = Body(default=None),
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> ApprovalResponse:
    request_id, ip_address = _request_meta(request)
    return await ApprovalService(db).approve_and_execute(
        tenant,
        approval_id,
        review_notes=payload.review_notes if payload else None,
        request_id=request_id,
        ip_address=ip_address,
    )


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject_proposal(
    approval_id: uuid.UUID,
    request: Request,
    payload: Optional[ApprovalDecisionRequest] = Body(default=None),
    tenant: TenantContext = Depends(
        require_roles(MembershipRole.OWNER, MembershipRole.MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> ApprovalResponse:
    request_id, ip_address = _request_meta(request)
    return await ApprovalService(db).reject_approval(
        tenant,
        approval_id,
        review_notes=payload.review_notes if payload else None,
        request_id=request_id,
        ip_address=ip_address,
    )
