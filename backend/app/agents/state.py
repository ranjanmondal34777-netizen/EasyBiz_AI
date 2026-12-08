from typing import Any, Dict, List, Optional, TypedDict


class AgentGraphState(TypedDict):
    user_message: str
    workflow_name: Optional[str]
    workflow_params: Dict[str, Any]
    conversation_history: List[Dict[str, str]]
    permitted_agents: List[str]
    selected_agents: List[str]
    router_reasoning: str
    agent_outputs: Dict[str, Dict[str, Any]]
    task_records: List[Dict[str, Any]]
    tool_traces: List[Dict[str, Any]]
    cards: List[Dict[str, Any]]
    pending_proposals: List[Dict[str, Any]]
    usage_events: List[Dict[str, Any]]
    final_response: str
    used_fallback: bool
    error_message: Optional[str]
