from app.agents.tools.base import AgentToolRegistry, register_many
from app.agents.tools.finance_tools import FINANCE_TOOLS
from app.agents.tools.inventory_tools import INVENTORY_TOOLS
from app.agents.tools.sales_tools import SALES_TOOLS


def build_default_tool_registry() -> AgentToolRegistry:
    registry = AgentToolRegistry()
    register_many(registry, INVENTORY_TOOLS)
    register_many(registry, FINANCE_TOOLS)
    register_many(registry, SALES_TOOLS)
    return registry
