from typing import List
import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import LLMAdapter, ProviderLLMAdapter
from app.agents.orchestrator import AgentOrchestrator
from app.core.tenant_context import TenantContext, get_tenant_context
from app.database.session import get_db
from app.schemas.agents import (
    AgentDefinitionResponse,
    AgentRunDetailResponse,
    AgentRunSummaryResponse,
    AIChatRequest,
    AIChatResponse,
    AIStatusResponse,
    ConversationHistoryResponse,
)

router = APIRouter(tags=["AI & Agents"])


def get_llm_adapter() -> LLMAdapter:
    """Dependency providing the configured LLM adapter (overridable in tests)."""
    return ProviderLLMAdapter()


def _request_meta(request: Request) -> tuple[str | None, str | None]:
    request_id = getattr(request.state, "request_id", None)
    ip_address = request.client.host if request.client else None
    return request_id, ip_address


@router.get("/ai/status", response_model=AIStatusResponse)
async def get_ai_status(
    _tenant: TenantContext = Depends(get_tenant_context),
    llm: LLMAdapter = Depends(get_llm_adapter),
    db: AsyncSession = Depends(get_db),
) -> AIStatusResponse:
    return AgentOrchestrator(db, llm=llm).get_ai_status()


@router.post("/ai/chat", response_model=AIChatResponse)
async def ai_chat(
    payload: AIChatRequest,
    request: Request,
    tenant: TenantContext = Depends(get_tenant_context),
    llm: LLMAdapter = Depends(get_llm_adapter),
    db: AsyncSession = Depends(get_db),
) -> AIChatResponse:
    request_id, ip_address = _request_meta(request)
    return await AgentOrchestrator(db, llm=llm).run_chat(
        tenant,
        payload,
        request_id=request_id,
        ip_address=ip_address,
    )


@router.get(
    "/ai/conversations/{conversation_id}",
    response_model=ConversationHistoryResponse,
)
async def get_conversation(
    conversation_id: str,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> ConversationHistoryResponse:
    return await AgentOrchestrator(db).get_conversation_history(
        tenant, conversation_id
    )


@router.get("/agents", response_model=List[AgentDefinitionResponse])
async def list_agents(
    _tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[AgentDefinitionResponse]:
    return await AgentOrchestrator(db).list_agents()


@router.get("/agents/runs", response_model=List[AgentRunSummaryResponse])
async def list_agent_runs(
    limit: int = Query(default=50, ge=1, le=200),
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> List[AgentRunSummaryResponse]:
    return await AgentOrchestrator(db).list_runs(tenant, limit=limit)


@router.get("/agents/runs/{run_id}", response_model=AgentRunDetailResponse)
async def get_agent_run(
    run_id: uuid.UUID,
    tenant: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
) -> AgentRunDetailResponse:
    return await AgentOrchestrator(db).get_run_detail(tenant, run_id)
