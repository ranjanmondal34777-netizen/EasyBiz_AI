import asyncio
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional
import uuid

from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.graph import _build_deterministic_fallback_reply, build_agent_graph
from app.agents.llm import LLMAdapter, ProviderLLMAdapter, heuristic_route_agents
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
    ApprovalActionType,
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
from app.schemas.approvals import ApprovalResponse
from app.services.approval_service import ApprovalService

logger = logging.getLogger(__name__)

DEFAULT_SPECIALIZED_AGENTS = (
    "inventory_agent",
    "finance_agent",
    "sales_agent",
    "supplier_agent",
    "customer_agent",
    "marketing_agent",
    "bi_agent",
)

WORKFLOW_PROMPTS = {
    "low_stock_purchasing": "Prepare a reorder Purchase Order proposal for low-stock items.",
    "daily_report": "Generate today's daily financial report comparing sales, invoices, expenses, and prior period.",
    "customer_retention": "Identify inactive customers and draft a customer retention campaign proposal.",
    "profit_decline": "Analyze recent profit decline drivers, expenses, discounts, and stock-outs.",
}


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
        self.approvals = ApprovalService(db)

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

    async def run_workflow(
        self,
        tenant: TenantContext,
        *,
        workflow_name: str,
        params: Optional[Dict[str, Any]] = None,
        conversation_id: Optional[str] = None,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> AIChatResponse:
        message = WORKFLOW_PROMPTS.get(workflow_name, f"Run workflow {workflow_name}")
        return await self._execute_graph(
            tenant=tenant,
            message=message,
            conversation_id=conversation_id,
            workflow_name=workflow_name,
            workflow_params=params or {},
            request_id=request_id,
            ip_address=ip_address,
        )

    async def run_chat(
        self,
        tenant: TenantContext,
        payload: AIChatRequest,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> AIChatResponse:
        return await self._execute_graph(
            tenant=tenant,
            message=payload.message,
            conversation_id=payload.conversation_id,
            workflow_name=None,
            workflow_params={},
            request_id=request_id,
            ip_address=ip_address,
        )

    async def _execute_graph(
        self,
        *,
        tenant: TenantContext,
        message: str,
        conversation_id: Optional[str],
        workflow_name: Optional[str],
        workflow_params: Dict[str, Any],
        request_id: Optional[str],
        ip_address: Optional[str],
    ) -> AIChatResponse:
        conv_id = conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
        permitted = await self._get_permitted_specialized_agents(tenant)

        mem_stmt = (
            select(AgentMemory)
            .where(
                AgentMemory.business_id == tenant.business_id,
                AgentMemory.user_id == tenant.user_id,
                AgentMemory.conversation_id == conv_id,
            )
            .order_by(AgentMemory.created_at.asc())
        )
        past_mem = (await self.db.execute(mem_stmt)).scalars().all()
        history = [
            {"role": m.role or "user", "content": m.content or ""}
            for m in past_mem[-10:]
            if m.content
        ]

        run = AgentRun(
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            conversation_id=conv_id,
            user_message=message,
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

        try:
            final_state = await asyncio.wait_for(
                graph.ainvoke(
                    {
                        "user_message": message,
                        "workflow_name": workflow_name,
                        "workflow_params": workflow_params,
                        "conversation_history": history,
                        "permitted_agents": permitted,
                        "selected_agents": [],
                        "router_reasoning": "",
                        "agent_outputs": {},
                        "task_records": [],
                        "tool_traces": [],
                        "cards": [],
                        "pending_proposals": [],
                        "usage_events": [],
                        "final_response": "",
                        "used_fallback": False,
                        "error_message": None,
                    }
                ),
                timeout=22.0,
            )
        except Exception as exc:
            logger.warning(
                "Agent graph execution fell back cleanly after error/timeout: %s",
                exc,
            )
            final_state = {
                "selected_agents": heuristic_route_agents(message, permitted),
                "task_records": [],
                "tool_traces": [],
                "agent_outputs": {},
                "cards": [],
                "pending_proposals": [],
                "usage_events": [],
                "final_response": "",
                "used_fallback": True,
                "error_message": f"{type(exc).__name__}: {exc}",
            }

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

        # Persist pending approval proposals (NEVER auto-execute consequential writes)
        created_approvals = []
        for prop in final_state.get("pending_proposals", []):
            approval = await self.approvals.create_proposal(
                tenant,
                agent_run_id=run.id,
                requested_by_agent=prop["requested_by_agent"],
                action_type=ApprovalActionType(prop["action_type"]),
                title=prop["title"],
                summary=prop["summary"],
                proposed_payload=prop["proposed_payload"],
            )
            created_approvals.append(approval)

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
        final_reply = (final_state.get("final_response") or "").strip()
        agent_outputs = final_state.get("agent_outputs", {})
        if not final_reply:
            freshness_ist = datetime.now(timezone.utc).astimezone(
                ZoneInfo("Asia/Kolkata")
            ).strftime("%d %b %Y, %I:%M %p IST")
            final_reply = _build_deterministic_fallback_reply(
                agent_outputs=agent_outputs,
                freshness_ist=freshness_ist,
                reason=final_state.get("error_message") or "structured summary fallback",
            )
        if created_approvals:
            inv_items = (
                agent_outputs.get("inventory_agent", {})
                .get("get_low_stock_products", {})
                .get("items", [])
            )
            item_names = [
                str(it.get("name"))
                for it in inv_items[:4]
                if isinstance(it, dict) and it.get("name")
            ]
            approval_titles = ", ".join(appr.title for appr in created_approvals)
            has_approval_ref = "approvals" in final_reply.lower()
            has_title_ref = any(
                appr.title.lower() in final_reply.lower() for appr in created_approvals
            )
            if not (has_approval_ref and has_title_ref):
                stock_prefix = (
                    f"Found {len(inv_items)} low-stock item(s) ({', '.join(item_names)}) and "
                    if item_names
                    else ""
                )
                final_reply = (
                    f"{final_reply}\n\n"
                    f"**Pending Approval Queued:** {stock_prefix}"
                    f"queued **{approval_titles}** for your review in **Approvals**."
                )

        run.final_response = final_reply
        run.cards = final_state.get("cards", [])
        run.error_message = final_state.get("error_message")
        run.status = AgentRunStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)

        self.db.add(
            AgentMemory(
                business_id=tenant.business_id,
                user_id=tenant.user_id,
                conversation_id=conv_id,
                role="user",
                content=message,
            )
        )
        self.db.add(
            AgentMemory(
                business_id=tenant.business_id,
                user_id=tenant.user_id,
                conversation_id=conv_id,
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
                "conversation_id": conv_id,
                "workflow_name": workflow_name,
                "selected_agents": run.selected_agents,
                "approvals_proposed": len(created_approvals),
                "used_fallback": final_state.get("used_fallback", False),
                "total_tokens": total_tokens,
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(run)
        for appr in created_approvals:
            await self.db.refresh(appr)

        return AIChatResponse(
            run_id=run.id,
            conversation_id=conv_id,
            reply=final_reply,
            message=final_reply,
            summary=final_reply,
            agents_used=run.selected_agents,
            cards=[AIChatCard.model_validate(c) for c in (run.cards or [])],
            approvals_created=[
                ApprovalResponse.model_validate(a) for a in created_approvals
            ],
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
