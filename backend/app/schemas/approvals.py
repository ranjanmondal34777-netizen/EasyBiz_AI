from datetime import datetime
from typing import Any, Dict, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.agents import ApprovalActionType, ApprovalStatus


class ApprovalDecisionRequest(BaseModel):
    review_notes: Optional[str] = Field(default=None, max_length=500)


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    agent_run_id: Optional[uuid.UUID] = None
    requested_by_agent: str
    action_type: ApprovalActionType
    title: str
    summary: str
    proposed_payload: Dict[str, Any]
    status: ApprovalStatus
    reviewed_by: Optional[uuid.UUID] = None
    review_notes: Optional[str] = None
    idempotency_key: str
    executed_entity_type: Optional[str] = None
    executed_entity_id: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None


class NotificationEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    channel: str
    recipient_count: int
    subject: str
    message_body: str
    status: str
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    created_at: datetime
