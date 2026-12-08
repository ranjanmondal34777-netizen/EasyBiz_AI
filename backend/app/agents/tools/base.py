from dataclasses import dataclass
from time import perf_counter
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Optional, Type

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError
from app.core.tenant_context import TenantContext
from app.models.membership import MembershipRole


@dataclass(frozen=True)
class ToolCallOutcome:
    tool_name: str
    input_args: Dict[str, Any]
    output: Dict[str, Any]
    duration_ms: int
    status: str = "success"


ToolHandler = Callable[
    [TenantContext, AsyncSession, BaseModel], Awaitable[Dict[str, Any]]
]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    agent_slug: str
    description: str
    allowed_roles: frozenset[MembershipRole]
    input_schema: Type[BaseModel]
    handler: ToolHandler


class AgentToolRegistry:
    """Permission-scoped registry that binds TenantContext and DB from server state."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def tools_for_agent(
        self, agent_slug: str, role: MembershipRole
    ) -> List[ToolSpec]:
        return [
            spec
            for spec in self._tools.values()
            if spec.agent_slug == agent_slug and role in spec.allowed_roles
        ]

    async def execute(
        self,
        *,
        tool_name: str,
        tenant: TenantContext,
        db: AsyncSession,
        raw_args: Optional[Dict[str, Any]] = None,
    ) -> ToolCallOutcome:
        spec = self._tools.get(tool_name)
        if spec is None:
            raise ValueError(f"Unknown tool '{tool_name}'")

        if tenant.role not in spec.allowed_roles:
            raise ForbiddenError(
                f"Role '{tenant.role.value}' cannot execute tool '{tool_name}'"
            )

        validated = spec.input_schema.model_validate(raw_args or {})
        start = perf_counter()
        try:
            output = await spec.handler(tenant, db, validated)
            elapsed_ms = int((perf_counter() - start) * 1000)
            return ToolCallOutcome(
                tool_name=tool_name,
                input_args=validated.model_dump(mode="json"),
                output=output,
                duration_ms=elapsed_ms,
                status="success",
            )
        except Exception as exc:
            elapsed_ms = int((perf_counter() - start) * 1000)
            return ToolCallOutcome(
                tool_name=tool_name,
                input_args=validated.model_dump(mode="json"),
                output={"error": f"{type(exc).__name__}: {exc}"},
                duration_ms=elapsed_ms,
                status="failed",
            )


def all_roles() -> frozenset[MembershipRole]:
    return frozenset(
        {
            MembershipRole.OWNER,
            MembershipRole.MANAGER,
            MembershipRole.CASHIER,
            MembershipRole.ACCOUNTANT,
        }
    )


def register_many(registry: AgentToolRegistry, specs: Iterable[ToolSpec]) -> None:
    for spec in specs:
        registry.register(spec)
