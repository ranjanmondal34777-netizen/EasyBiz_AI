from datetime import datetime, timezone
from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.graph import build_agent_graph
from app.agents.llm import LLMAdapter, ProviderLLMAdapter
from app.agents.tools import build_default_tool_registry
from app.agents.tools.base import AgentToolRegistry
from app.core.exceptions import NotFoundError
from app.core.tenant_context import TenantContext
from app.models.agents import (
    AgentDefinition,
    AgentMemory,
    AgentRun,
    AgentRunStatus,
    AgentTask,
    AgentToolCall,
    AIUsage,
)
from app.repositories.audit_repo import AuditRepository
from app.schemas.agents import (
    AgentDefinitionResponse,
    AgentRunDetailResponse,
    AgentRunSummaryResponse,
    AgentTaskTraceResponse,
    AgentToolCallTraceResponse,
    AIChatCard,
    AIChatRequest,
    AIChatResponse,
    AIStatusResponse,
    AIUsageResponse,
    ConversationHistoryResponse,
    ConversationMessageResponse,
)

DEFAULT_SPECIALIZED_AGENTS = ("inventory_agent", "finance_agent", "sales_agent")


class AgentOrchestrator:
    def __init__(
        self,
        db: AsyncSession,
        *,
        llm: Optional[LLMAdapter] = None,
        registry: Optional[AgentToolRegistry] = None,
    ) -> None:
        self.db = db
        self.llm = llm or ProviderLLMAdapter()
        self.registry = registry or build_default_tool_registry()
        self.audit = AuditRepository(db)

    def get_ai_status(self) -> AIStatusResponse:
        if isinstance(self.llm, ProviderLLMAdapter):
            provider, model_name = self.llm.active_provider_info()
            return AIStatusResponse(
                configured=self.llm.is_configured(),
                provider=provider,
                model_name=model_name,
            )
        return AIStatusResponse(
            configured=self.llm.is_configured(),
            provider="custom",
            model_name="custom",
        )

    async def list_agents(self) -> List[AgentDefinitionResponse]:
        stmt = (
            select(AgentDefinition)
            .where(AgentDefinition.is_active.is_(True))
            .order_by(AgentDefinition.slug.asc())
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return [AgentDefinitionResponse.model_validate(a) for a in rows]

    async def _get_permitted_specialized_agents(
        self, tenant: TenantContext
    ) -> List[str]:
        stmt = select(AgentDefinition).where(
            AgentDefinition.is_active.is_(True),
            AgentDefinition.slug.in_(DEFAULT_SPECIALIZED_AGENTS),
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        if not rows:
            # Fallback if definitions were not seeded
            return [
                slug
                for slug in DEFAULT_SPECIALIZED_AGENTS
                if self.registry.tools_for_agent(slug, tenant.role)
            ]
        return [
            a.slug
            for a in rows
            if tenant.role.value in (a.allowed_roles or [])
            and self.registry.tools_for_agent(a.slug, tenant.role)
        ]

    async def run_chat(
        self,
        tenant: TenantContext,
        payload: AIChatRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> AIChatResponse:
        conversation_id = payload.conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
        permitted = await self._get_permitted_specialized_agents(tenant)

        # Load recent conversation memory strictly scoped to tenant & user
        mem_stmt = (
            select(AgentMemory)
            .where(
                AgentMemory.business_id == tenant.business_id,
                AgentMemory.user_id == tenant.user_id,
                AgentMemory.conversation_id == conversation_id,
            )
            .order_by(AgentMemory.created_at.asc())
        )
        past_mem = (await self.db.execute(mem_stmt)).scalars().all()
        history = [{"role": m.role, "content": m.content} for m in past_mem[-10:]]

        run = AgentRun(
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            conversation_id=conversation_id,
            user_message=payload.message,
            status=AgentRunStatus.RUNNING,
            selected_agents=[],
        )
        self.db.add(run)
        await self.db.flush()

        graph = build_agent_graph(
            tenant=tenant,
            db=self.db,
            llm=self.llm,
            registry=self.registry,
        )

        final_state = await graph.ainvoke(
            {
                "user_message": payload.message,
                "conversation_history": history,
                "permitted_agents": permitted,
                "selected_agents": [],
                "router_reasoning": "",
                "agent_outputs": {},
                "task_records": [],
                "tool_traces": [],
                "cards": [],
                "usage_events": [],
                "final_response": "",
                "used_fallback": False,
                "error_message": None,
            }
        )

        # Persist tasks & tool calls
        task_id_by_slug = {}
        for tr in final_state.get("task_records", []):
            task = AgentTask(
                agent_run_id=run.id,
                business_id=tenant.business_id,
                agent_slug=tr["agent_slug"],
                input_payload=tr["input_payload"],
                output_payload=tr["output_payload"],
                status=tr["status"],
                started_at=tr["started_at"],
                completed_at=tr["completed_at"],
            )
            self.db.add(task)
            await self.db.flush()
            task_id_by_slug[tr["agent_slug"]] = task.id

        for tc in final_state.get("tool_traces", []):
            self.db.add(
                AgentToolCall(
                    agent_run_id=run.id,
                    agent_task_id=task_id_by_slug.get(tc["agent_slug"]),
                    business_id=tenant.business_id,
                    tool_name=tc["tool_name"],
                    input_args=tc["input_args"],
                    output_summary=tc["output_summary"],
                    duration_ms=tc["duration_ms"],
                    status=tc["status"],
                )
            )

        total_tokens = 0
        provider_used = self.get_ai_status().provider
        for ue in final_state.get("usage_events", []):
            provider_used = ue["provider"]
            total_tokens += int(ue["total_tokens"])
            self.db.add(
                AIUsage(
                    business_id=tenant.business_id,
                    agent_run_id=run.id,
                    provider=ue["provider"],
                    model_name=ue["model_name"],
                    prompt_tokens=ue["prompt_tokens"],
                    completion_tokens=ue["completion_tokens"],
                    total_tokens=ue["total_tokens"],
                )
            )

        run.selected_agents = final_state.get("selected_agents", [])
        run.final_response = final_state.get("final_response", "")
        run.cards = final_state.get("cards", [])
        run.error_message = final_state.get("error_message")
        run.status = AgentRunStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)

        # Persist conversation memory turns
        self.db.add(
            AgentMemory(
                business_id=tenant.business_id,
                user_id=tenant.user_id,
                conversation_id=conversation_id,
                role="user",
                content=payload.message,
            )
        )
        self.db.add(
            AgentMemory(
                business_id=tenant.business_id,
                user_id=tenant.user_id,
                conversation_id=conversation_id,
                role="assistant",
                content=run.final_response,
            )
        )

        await self.audit.append(
            action="ai.chat_executed",
            entity_type="agent_run",
            entity_id=str(run.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "conversation_id": conversation_id,
                "selected_agents": run.selected_agents,
                "used_fallback": final_state.get("used_fallback", False),
                "total_tokens": total_tokens,
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(run)

        return AIChatResponse(
            run_id=run.id,
            conversation_id=conversation_id,
            reply=run.final_response or "",
            agents_used=run.selected_agents,
            cards=[AIChatCard.model_validate(c) for c in (run.cards or [])],
            used_fallback=bool(final_state.get("used_fallback", False)),
            provider=provider_used,
            total_tokens=total_tokens,
            created_at=run.completed_at or run.started_at,
        )

    async def get_conversation_history(
        self, tenant: TenantContext, conversation_id: str
    ) -> ConversationHistoryResponse:
        stmt = (
            select(AgentRun)
            .where(
                AgentRun.business_id == tenant.business_id,
                AgentRun.user_id == tenant.user_id,
                AgentRun.conversation_id == conversation_id,
            )
            .order_by(AgentRun.started_at.asc())
        )
        runs = (await self.db.execute(stmt)).scalars().all()
        messages: List[ConversationMessageResponse] = []
        for r in runs:
            messages.append(
                ConversationMessageResponse(
                    run_id=r.id,
                    role="user",
                    content=r.user_message,
                    agents_used=[],
                    cards=[],
                    created_at=r.started_at,
                )
            )
            if r.final_response is not None:
                messages.append(
                    ConversationMessageResponse(
                        run_id=r.id,
                        role="assistant",
                        content=r.final_response,
                        agents_used=r.selected_agents or [],
                        cards=[
                            AIChatCard.model_validate(c) for c in (r.cards or [])
                        ],
                        created_at=r.completed_at or r.started_at,
                    )
                )
        return ConversationHistoryResponse(
            conversation_id=conversation_id,
            messages=messages,
        )

    async def list_runs(
        self, tenant: TenantContext, *, limit: int = 50
    ) -> List[AgentRunSummaryResponse]:
        stmt = (
            select(AgentRun)
            .where(AgentRun.business_id == tenant.business_id)
            .order_by(AgentRun.started_at.desc())
            .limit(limit)
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return [AgentRunSummaryResponse.model_validate(r) for r in rows]

    async def get_run_detail(
        self, tenant: TenantContext, run_id: uuid.UUID
    ) -> AgentRunDetailResponse:
        stmt = (
            select(AgentRun)
            .options(
                selectinload(AgentRun.tasks),
                selectinload(AgentRun.tool_calls),
                selectinload(AgentRun.usage_records),
            )
            .where(
                AgentRun.id == run_id,
                AgentRun.business_id == tenant.business_id,
            )
        )
        run = (await self.db.execute(stmt)).scalar_one_or_none()
        if run is None:
            raise NotFoundError("Agent run not found")

        return AgentRunDetailResponse(
            id=run.id,
            business_id=run.business_id,
            user_id=run.user_id,
            conversation_id=run.conversation_id,
            user_message=run.user_message,
            status=run.status,
            selected_agents=run.selected_agents or [],
            final_response=run.final_response,
            error_message=run.error_message,
            started_at=run.started_at,
            completed_at=run.completed_at,
            tasks=[AgentTaskTraceResponse.model_validate(t) for t in run.tasks],
            tool_calls=[
                AgentToolCallTraceResponse.model_validate(tc)
                for tc in run.tool_calls
            ],
            usage=[AIUsageResponse.model_validate(u) for u in run.usage_records],
        )
