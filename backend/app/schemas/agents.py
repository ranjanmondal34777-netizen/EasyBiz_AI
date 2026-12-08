from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.agents import AgentRunStatus


from app.schemas.approvals import ApprovalResponse


class AIChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=120)


class AICardMetric(BaseModel):
    label: str
    value: str


class AIChatCard(BaseModel):
    type: str
    title: str
    metrics: List[AICardMetric] = Field(default_factory=list)
    items: List[Dict[str, Any]] = Field(default_factory=list)


class AIChatResponse(BaseModel):
    run_id: uuid.UUID
    conversation_id: str
    reply: str
    message: Optional[str] = None
    summary: Optional[str] = None
    agents_used: List[str] = Field(default_factory=list)
    cards: List[AIChatCard] = Field(default_factory=list)
    approvals_created: List[ApprovalResponse] = Field(default_factory=list)
    used_fallback: bool = False
    provider: str
    total_tokens: int = 0
    created_at: datetime


class AIStatusResponse(BaseModel):
    configured: bool
    provider: str
    model_name: str


class AgentDefinitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str
    allowed_roles: List[str]
    is_active: bool


class AgentTaskTraceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_slug: str
    status: str
    input_payload: Dict[str, Any]
    output_payload: Optional[Dict[str, Any]] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class AgentToolCallTraceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_task_id: Optional[uuid.UUID] = None
    tool_name: str
    input_args: Dict[str, Any]
    output_summary: Optional[Dict[str, Any]] = None
    duration_ms: int
    status: str
    created_at: datetime


class AIUsageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    created_at: datetime


class AgentRunSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    user_id: uuid.UUID
    conversation_id: str
    user_message: str
    status: AgentRunStatus
    selected_agents: List[str]
    final_response: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class AgentRunDetailResponse(AgentRunSummaryResponse):
    error_message: Optional[str] = None
    tasks: List[AgentTaskTraceResponse] = Field(default_factory=list)
    tool_calls: List[AgentToolCallTraceResponse] = Field(default_factory=list)
    usage: List[AIUsageResponse] = Field(default_factory=list)


class ConversationMessageResponse(BaseModel):
    run_id: uuid.UUID
    role: str
    content: str
    agents_used: List[str] = Field(default_factory=list)
    cards: List[AIChatCard] = Field(default_factory=list)
    created_at: datetime


class ConversationHistoryResponse(BaseModel):
    conversation_id: str
    messages: List[ConversationMessageResponse] = Field(default_factory=list)
