from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ConflictError, ForbiddenError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.agents import (
    AgentApproval,
    ApprovalActionType,
    ApprovalStatus,
    IdempotencyRecord,
    NotificationEvent,
)
from app.models.inventory import MovementType
from app.models.membership import MembershipRole
from app.models.procurement import PurchaseOrderStatus
from app.repositories.audit_repo import AuditRepository
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.approvals import ApprovalResponse, NotificationEventResponse
from app.schemas.procurement import PurchaseOrderCreate, PurchaseOrderItemCreate
from app.services.procurement_service import ProcurementService


class ApprovalService:
    """Human-in-the-loop approval & idempotent execution engine."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.procurement = ProcurementService(db)
        self.inventory = InventoryRepository(db)
        self.audit = AuditRepository(db)

    async def create_proposal(
        self,
        tenant: TenantContext,
        *,
        agent_run_id: Optional[uuid.UUID],
        requested_by_agent: str,
        action_type: ApprovalActionType,
        title: str,
        summary: str,
        proposed_payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> AgentApproval:
        key = idempotency_key or f"{action_type.value}-{uuid.uuid4().hex[:16]}"
        approval = AgentApproval(
            business_id=tenant.business_id,
            agent_run_id=agent_run_id,
            requested_by_agent=requested_by_agent,
            action_type=action_type,
            title=title[:200],
            summary=summary,
            proposed_payload=proposed_payload,
            status=ApprovalStatus.PENDING,
            idempotency_key=key,
        )
        self.db.add(approval)
        await self.db.flush()
        return approval

    async def list_approvals(
        self,
        tenant: TenantContext,
        *,
        status: Optional[ApprovalStatus] = None,
    ) -> List[ApprovalResponse]:
        stmt = select(AgentApproval).where(
            AgentApproval.business_id == tenant.business_id
        )
        if status is not None:
            stmt = stmt.where(AgentApproval.status == status)
        stmt = stmt.order_by(AgentApproval.created_at.desc())
        rows = (await self.db.execute(stmt)).scalars().all()
        return [ApprovalResponse.model_validate(a) for a in rows]

    async def list_notifications(
        self, tenant: TenantContext
    ) -> List[NotificationEventResponse]:
        stmt = (
            select(NotificationEvent)
            .where(NotificationEvent.business_id == tenant.business_id)
            .order_by(NotificationEvent.created_at.desc())
            .limit(50)
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return [NotificationEventResponse.model_validate(n) for n in rows]

    async def approve_and_execute(
        self,
        tenant: TenantContext,
        approval_id: uuid.UUID,
        *,
        review_notes: Optional[str] = None,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> ApprovalResponse:
        if tenant.role not in (MembershipRole.OWNER, MembershipRole.MANAGER):
            raise ForbiddenError(
                "Only business owners or managers can approve AI proposals"
            )

        stmt = (
            select(AgentApproval)
            .where(
                AgentApproval.id == approval_id,
                AgentApproval.business_id == tenant.business_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        approval = (await self.db.execute(stmt)).scalar_one_or_none()
        if approval is None:
            raise NotFoundError("Approval request not found")

        # Idempotency check: if already executed or idempotency record exists, return idempotently
        idem_stmt = select(IdempotencyRecord).where(
            IdempotencyRecord.business_id == tenant.business_id,
            IdempotencyRecord.idempotency_key == approval.idempotency_key,
        )
        existing_idem = (await self.db.execute(idem_stmt)).scalar_one_or_none()
        if existing_idem is not None or approval.status == ApprovalStatus.EXECUTED:
            return ApprovalResponse.model_validate(approval)

        if approval.status == ApprovalStatus.REJECTED:
            raise ConflictError("Rejected proposal cannot be approved")

        now = datetime.now(timezone.utc)
        payload = approval.proposed_payload

        if approval.action_type == ApprovalActionType.CREATE_PURCHASE_ORDER:
            raw_items = payload.get("items") or []
            po_payload = PurchaseOrderCreate(
                supplier_id=uuid.UUID(str(payload["supplier_id"])),
                warehouse_id=uuid.UUID(str(payload["warehouse_id"]))
                if payload.get("warehouse_id")
                else None,
                notes=payload.get("notes") or approval.summary,
                items=[
                    PurchaseOrderItemCreate(
                        product_id=uuid.UUID(str(it["product_id"])),
                        quantity=Decimal(str(it["quantity"])),
                        unit_cost=Decimal(str(it["unit_cost"]))
                        if it.get("unit_cost") is not None
                        else None,
                        tax_rate=Decimal(str(it["tax_rate"]))
                        if it.get("tax_rate") is not None
                        else None,
                    )
                    for it in raw_items
                ],
            )
            po = await self.procurement.create_purchase_order_in_tx(
                tenant,
                po_payload,
                status=PurchaseOrderStatus.APPROVED,
                approved_by=tenant.user_id,
                approved_at=now,
                request_id=request_id,
                ip_address=ip_address,
            )
            approval.executed_entity_type = "purchase_order"
            approval.executed_entity_id = str(po.id)

        elif approval.action_type == ApprovalActionType.SEND_MARKETING_CAMPAIGN:
            recipients = payload.get("recipients") or []
            message_body = str(payload.get("message_body") or approval.summary)
            channel = str(payload.get("channel") or "whatsapp_simulated")
            event = NotificationEvent(
                business_id=tenant.business_id,
                channel=channel,
                recipient_count=len(recipients),
                subject=str(payload.get("campaign_title") or approval.title),
                message_body=message_body,
                status="logged",
                reference_type="agent_approval",
                reference_id=str(approval.id),
                payload={"recipients": recipients},
                created_by=tenant.user_id,
            )
            self.db.add(event)
            await self.db.flush()
            approval.executed_entity_type = "notification_event"
            approval.executed_entity_id = str(event.id)

        elif approval.action_type == ApprovalActionType.ADJUST_STOCK:
            product_id = uuid.UUID(str(payload["product_id"]))
            warehouse_id = (
                uuid.UUID(str(payload["warehouse_id"]))
                if payload.get("warehouse_id")
                else (await self.inventory.get_default_warehouse(tenant)).id  # type: ignore[union-attr]
            )
            delta = Decimal(str(payload["quantity_delta"]))
            balance = await self.inventory.get_or_create_balance_for_update(
                tenant, product_id=product_id, warehouse_id=warehouse_id
            )
            new_qty = balance.quantity + delta
            if new_qty < Decimal("0.000"):
                raise AppException(
                    message="Stock adjustment would result in negative inventory",
                    status_code=422,
                    code="insufficient_stock",
                )
            balance.quantity = new_qty
            mv = await self.inventory.record_movement(
                tenant,
                product_id=product_id,
                warehouse_id=warehouse_id,
                movement_type=MovementType.ADJUSTMENT,
                quantity_delta=delta,
                reference_type="agent_approval",
                reference_id=str(approval.id),
                notes=str(payload.get("notes") or approval.summary),
            )
            approval.executed_entity_type = "stock_movement"
            approval.executed_entity_id = str(mv.id)

        approval.status = ApprovalStatus.EXECUTED
        approval.reviewed_by = tenant.user_id
        approval.reviewed_at = now
        approval.review_notes = review_notes.strip() if review_notes else None

        self.db.add(
            IdempotencyRecord(
                business_id=tenant.business_id,
                idempotency_key=approval.idempotency_key,
                endpoint_or_action="approval.approve",
                response_payload={
                    "approval_id": str(approval.id),
                    "executed_entity_type": approval.executed_entity_type,
                    "executed_entity_id": approval.executed_entity_id,
                },
            )
        )

        await self.audit.append(
            action="approval.executed",
            entity_type="agent_approval",
            entity_id=str(approval.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "action_type": approval.action_type.value,
                "executed_entity_type": approval.executed_entity_type,
                "executed_entity_id": approval.executed_entity_id,
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(approval)
        return ApprovalResponse.model_validate(approval)

    async def reject_approval(
        self,
        tenant: TenantContext,
        approval_id: uuid.UUID,
        *,
        review_notes: Optional[str] = None,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> ApprovalResponse:
        if tenant.role not in (MembershipRole.OWNER, MembershipRole.MANAGER):
            raise ForbiddenError(
                "Only business owners or managers can reject AI proposals"
            )

        stmt = (
            select(AgentApproval)
            .where(
                AgentApproval.id == approval_id,
                AgentApproval.business_id == tenant.business_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        approval = (await self.db.execute(stmt)).scalar_one_or_none()
        if approval is None:
            raise NotFoundError("Approval request not found")
        if approval.status != ApprovalStatus.PENDING:
            raise ConflictError(
                f"Only pending approvals can be rejected (current: {approval.status.value})"
            )

        approval.status = ApprovalStatus.REJECTED
        approval.reviewed_by = tenant.user_id
        approval.reviewed_at = datetime.now(timezone.utc)
        approval.review_notes = review_notes.strip() if review_notes else None

        await self.audit.append(
            action="approval.rejected",
            entity_type="agent_approval",
            entity_id=str(approval.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "action_type": approval.action_type.value,
                "review_notes": approval.review_notes,
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(approval)
        return ApprovalResponse.model_validate(approval)
