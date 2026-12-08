import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import LLMAdapter, LLMRouterResult, LLMTextResult, LLMCallUsage, heuristic_route_agents
from app.agents.prompts.system_prompts import (
    EXECUTIVE_SYNTHESIZER_SYSTEM_PROMPT,
    wrap_untrusted_block,
)
from app.agents.state import AgentGraphState
from app.agents.tools.base import AgentToolRegistry
from app.core.tenant_context import TenantContext

IST = ZoneInfo("Asia/Kolkata")

WORKFLOW_AGENTS: Dict[str, List[str]] = {
    "low_stock_purchasing": ["inventory_agent", "sales_agent", "supplier_agent"],
    "daily_report": ["sales_agent", "finance_agent", "bi_agent"],
    "customer_retention": ["customer_agent", "marketing_agent"],
    "profit_decline": [
        "finance_agent",
        "sales_agent",
        "inventory_agent",
        "bi_agent",
    ],
}


def _build_cards_for_agent(
    agent_slug: str, tool_results: Dict[str, Dict[str, Any]]
) -> List[Dict[str, Any]]:
    cards: List[Dict[str, Any]] = []

    if agent_slug == "inventory_agent":
        low = tool_results.get("get_low_stock_products", {})
        summary = tool_results.get("get_stock_summary", {})
        exp = tool_results.get("get_expiring_products", {})
        cards.append(
            {
                "type": "inventory_summary",
                "title": "Inventory Health",
                "metrics": [
                    {
                        "label": "Active SKUs",
                        "value": str(summary.get("total_active_skus", 0)),
                    },
                    {
                        "label": "Low-Stock Items",
                        "value": str(low.get("low_stock_count", 0)),
                    },
                    {
                        "label": "Expiring ≤15d",
                        "value": str(exp.get("expiring_count", 0)),
                    },
                    {
                        "label": "Retail Stock Value",
                        "value": f"₹{summary.get('retail_valuation_inr', '0.00')}",
                    },
                ],
                "items": (exp.get("items", []) + low.get("items", []))[:8],
            }
        )

    elif agent_slug == "finance_agent":
        fin = tool_results.get("get_financial_summary", {})
        rec = tool_results.get("get_outstanding_receivables", {})
        gst = tool_results.get("get_gst_tax_summary", {})
        cards.append(
            {
                "type": "finance_summary",
                "title": "Financial & GST Summary",
                "metrics": [
                    {
                        "label": "Revenue",
                        "value": f"₹{fin.get('revenue_inr', '0.00')}",
                    },
                    {
                        "label": "Expenses",
                        "value": f"₹{fin.get('total_expenses_inr', '0.00')}",
                    },
                    {
                        "label": "Net Profit",
                        "value": f"₹{fin.get('net_profit_inr', '0.00')}",
                    },
                    {
                        "label": "Outstanding Receivables",
                        "value": f"₹{rec.get('total_outstanding_inr', '0.00')}",
                    },
                    {
                        "label": "Net GST Liability",
                        "value": f"₹{gst.get('net_gst_liability_inr', '0.00')}",
                    },
                ],
                "items": rec.get("invoices", [])[:5],
            }
        )

    elif agent_slug == "sales_agent":
        sales = tool_results.get("get_sales_overview", {})
        top = tool_results.get("get_top_selling_products", {})
        cards.append(
            {
                "type": "sales_summary",
                "title": "Sales Performance",
                "metrics": [
                    {
                        "label": "Today's Sales",
                        "value": f"₹{sales.get('today_sales_inr', '0.00')}",
                    },
                    {
                        "label": "Last 7 Days",
                        "value": f"₹{sales.get('last_7_days_sales_inr', '0.00')}",
                    },
                    {
                        "label": "30-Day Orders",
                        "value": str(sales.get("completed_orders", 0)),
                    },
                ],
                "items": top.get("top_products", [])[:5],
            }
        )

    elif agent_slug == "supplier_agent":
        prop = tool_results.get("propose_purchase_order", {})
        comp = tool_results.get("compare_supplier_prices", {})
        payload = prop.get("proposed_payload", {})
        cards.append(
            {
                "type": "supplier_procurement",
                "title": "Supplier & Replenishment Proposal",
                "metrics": [
                    {
                        "label": "Compared SKUs",
                        "value": str(comp.get("compared_products_count", 0)),
                    },
                    {
                        "label": "Proposal Ready",
                        "value": "Pending Approval" if prop.get("has_proposal") else "None",
                    },
                    {
                        "label": "Estimated PO Total",
                        "value": f"₹{payload.get('estimated_total', '0.00')}",
                    },
                ],
                "items": payload.get("items", [])[:6],
            }
        )

    elif agent_slug == "customer_agent":
        inact = tool_results.get("get_inactive_customers", {})
        cards.append(
            {
                "type": "customer_retention",
                "title": "Customer Inactivity Insights",
                "metrics": [
                    {
                        "label": "Threshold",
                        "value": f"{inact.get('inactive_days_threshold', 30)} days",
                    },
                    {
                        "label": "Inactive Customers",
                        "value": str(inact.get("inactive_count", 0)),
                    },
                ],
                "items": inact.get("customers", [])[:6],
            }
        )

    elif agent_slug == "bi_agent":
        perf = tool_results.get("compare_period_performance", {})
        curr = perf.get("current_period", {})
        deltas = perf.get("deltas", {})
        cards.append(
            {
                "type": "bi_comparison",
                "title": f"BI Period Comparison ({perf.get('window_days', 7)}d)",
                "metrics": [
                    {
                        "label": "Current Sales",
                        "value": f"₹{curr.get('sales_inr', '0.00')}",
                    },
                    {
                        "label": "Sales Delta",
                        "value": f"₹{deltas.get('sales_delta_inr', '0.00')}",
                    },
                    {
                        "label": "Gross Margin",
                        "value": f"₹{curr.get('gross_margin_inr', '0.00')}",
                    },
                    {
                        "label": "Margin Delta",
                        "value": f"₹{deltas.get('gross_margin_delta_inr', '0.00')}",
                    },
                ],
                "items": [],
            }
        )

    return cards


def _build_deterministic_fallback_reply(
    *,
    agent_outputs: Dict[str, Dict[str, Any]],
    freshness_ist: str,
    reason: str,
) -> str:
    lines: List[str] = [
        f"Here is your verified business summary (offline-safe mode — {reason}; data as of {freshness_ist}):"
    ]

    if "inventory_agent" in agent_outputs:
        inv = agent_outputs["inventory_agent"]
        summary = inv.get("get_stock_summary", {})
        low = inv.get("get_low_stock_products", {})
        exp = inv.get("get_expiring_products", {})
        lines.append(
            f"\n**Inventory:** {summary.get('total_active_skus', 0)} active SKUs, "
            f"{low.get('low_stock_count', 0)} low-stock item(s), "
            f"{exp.get('expiring_count', 0)} expiring/expired item(s) within 15 days, "
            f"retail stock value ₹{summary.get('retail_valuation_inr', '0.00')}."
        )
        for item in low.get("items", [])[:5]:
            lines.append(
                f"- {item['name']} ({item['sku']}): {item['current_stock']} {item['unit']} "
                f"(reorder level {item['reorder_level']}, gap {item['reorder_gap']})"
            )
        if exp.get("items"):
            lines.append("\n**Expiring / Clearance Candidates (≤ 15 days):**")
            for item in exp["items"][:5]:
                days = item["days_to_expiry"]
                status_note = (
                    f"EXPIRED {abs(days)}d ago — recommend Write Off"
                    if days < 0
                    else f"expires in {days}d ({item['expiry_date']}) — recommend clearance discount"
                )
                batch_txt = f" [Batch {item['batch_number']}]" if item.get("batch_number") else ""
                lines.append(
                    f"- {item['name']} ({item['sku']}){batch_txt}: {item['current_stock']} {item['unit']} at ₹{item['selling_price_inr']} ({status_note})"
                )

    if "finance_agent" in agent_outputs:
        fin_out = agent_outputs["finance_agent"]
        fin = fin_out.get("get_financial_summary", {})
        rec = fin_out.get("get_outstanding_receivables", {})
        gst = fin_out.get("get_gst_tax_summary", {})
        lines.append(
            f"\n**Finance & GST:** Revenue ₹{fin.get('revenue_inr', '0.00')}, "
            f"Expenses ₹{fin.get('total_expenses_inr', '0.00')}, "
            f"Net Profit ₹{fin.get('net_profit_inr', '0.00')}, "
            f"Outstanding Receivables ₹{rec.get('total_outstanding_inr', '0.00')} "
            f"({rec.get('open_invoices_count', 0)} open invoice(s)), "
            f"Net GST Liability ₹{gst.get('net_gst_liability_inr', '0.00')}."
        )

    if "sales_agent" in agent_outputs:
        sal_out = agent_outputs["sales_agent"]
        sal = sal_out.get("get_sales_overview", {})
        lines.append(
            f"\n**Sales:** Today ₹{sal.get('today_sales_inr', '0.00')} "
            f"({sal.get('today_orders', 0)} order(s)), "
            f"Last 7 days ₹{sal.get('last_7_days_sales_inr', '0.00')}, "
            f"30-day total ₹{sal.get('period_sales_inr', '0.00')}."
        )

    if "supplier_agent" in agent_outputs:
        sup = agent_outputs["supplier_agent"].get("propose_purchase_order", {})
        if sup.get("has_proposal"):
            lines.append(
                f"\n**Supplier Proposal (Awaiting Approval):** {sup.get('summary')}"
            )
        else:
            lines.append(
                f"\n**Supplier Agent:** {sup.get('reason', 'No PO proposal generated.')}"
            )

    if "customer_agent" in agent_outputs:
        cust = agent_outputs["customer_agent"].get("get_inactive_customers", {})
        lines.append(
            f"\n**Customer Retention:** {cust.get('inactive_count', 0)} inactive customer(s) "
            f"(no purchase in {cust.get('inactive_days_threshold', 30)}+ days)."
        )

    if "marketing_agent" in agent_outputs:
        mkt = agent_outputs["marketing_agent"].get("propose_retention_campaign", {})
        if mkt.get("has_proposal"):
            lines.append(
                f"\n**Marketing Proposal (Awaiting Approval):** {mkt.get('summary')}"
            )
        else:
            lines.append(
                f"\n**Marketing Agent:** {mkt.get('reason', 'No campaign drafted.')}"
            )

    if "bi_agent" in agent_outputs:
        bi = agent_outputs["bi_agent"]
        perf = bi.get("compare_period_performance", {})
        drv = bi.get("analyze_profit_drivers", {})
        deltas = perf.get("deltas", {})
        lines.append(
            f"\n**BI Analysis:** Sales delta ₹{deltas.get('sales_delta_inr', '0.00')}, "
            f"Expenses delta ₹{deltas.get('expenses_delta_inr', '0.00')}, "
            f"Gross margin delta ₹{deltas.get('gross_margin_delta_inr', '0.00')}."
        )
        for d in drv.get("drivers_and_hypotheses", []):
            lines.append(f"- {d}")

    return "\n".join(lines)


def build_agent_graph(
    *,
    tenant: TenantContext,
    db: AsyncSession,
    llm: LLMAdapter,
    registry: AgentToolRegistry,
):
    """Build and compile the 3-node LangGraph workflow for Phases 4 & 5."""

    async def executive_router(state: AgentGraphState) -> Dict[str, Any]:
        wf = state.get("workflow_name")
        if wf and wf in WORKFLOW_AGENTS:
            permitted_set = set(state["permitted_agents"])
            selected = [a for a in WORKFLOW_AGENTS[wf] if a in permitted_set]
            return {
                "selected_agents": selected,
                "router_reasoning": f"Prebuilt workflow '{wf}' triggered.",
                "usage_events": list(state.get("usage_events", [])),
                "used_fallback": False,
                "error_message": None,
            }

        try:
            route_res = await asyncio.wait_for(
                llm.route_intent(
                    user_message=state["user_message"],
                    permitted_agents=state["permitted_agents"],
                    conversation_history=state["conversation_history"],
                ),
                timeout=8.0,
            )
        except Exception as exc:
            route_res = LLMRouterResult(
                agents=heuristic_route_agents(
                    state["user_message"], state["permitted_agents"]
                ),
                reasoning="Heuristic fallback after router timeout or error.",
                used_fallback=True,
                error=f"{type(exc).__name__}: {exc}",
            )
        usage_events = list(state.get("usage_events", []))
        if route_res.usage is not None and route_res.usage.total_tokens > 0:
            usage_events.append(
                {
                    "provider": route_res.usage.provider,
                    "model_name": route_res.usage.model_name,
                    "prompt_tokens": route_res.usage.prompt_tokens,
                    "completion_tokens": route_res.usage.completion_tokens,
                    "total_tokens": route_res.usage.total_tokens,
                }
            )
        return {
            "selected_agents": route_res.agents,
            "router_reasoning": route_res.reasoning,
            "usage_events": usage_events,
            "used_fallback": route_res.used_fallback,
            "error_message": route_res.error,
        }

    async def specialized_workers(state: AgentGraphState) -> Dict[str, Any]:
        agent_outputs: Dict[str, Dict[str, Any]] = {}
        task_records: List[Dict[str, Any]] = []
        tool_traces: List[Dict[str, Any]] = []
        cards: List[Dict[str, Any]] = []
        pending_proposals: List[Dict[str, Any]] = []

        wf_params = state.get("workflow_params") or {}
        inactive_days = int(wf_params.get("inactive_days", 30))

        agent_tool_plan: Dict[str, List[tuple[str, Dict[str, Any]]]] = {
            "inventory_agent": [
                ("get_low_stock_products", {}),
                ("get_expiring_products", {}),
                ("get_stock_summary", {}),
                ("get_recent_stock_movements", {}),
            ],
            "finance_agent": [
                ("get_financial_summary", {}),
                ("get_outstanding_receivables", {}),
                ("get_gst_tax_summary", {}),
                ("get_recent_expenses", {}),
            ],
            "sales_agent": [
                ("get_sales_overview", {}),
                ("get_top_selling_products", {}),
            ],
            "supplier_agent": [
                ("compare_supplier_prices", {}),
                ("propose_purchase_order", {}),
            ],
            "customer_agent": [
                ("get_inactive_customers", {"inactive_days": inactive_days}),
            ],
            "marketing_agent": [
                (
                    "propose_retention_campaign",
                    {
                        "inactive_days": inactive_days,
                        "offer_text": wf_params.get("offer_text"),
                    },
                ),
            ],
            "bi_agent": [
                ("compare_period_performance", {"days": int(wf_params.get("days", 7))}),
                ("analyze_profit_drivers", {"days": int(wf_params.get("days", 30))}),
            ],
        }

        for agent_slug in state["selected_agents"]:
            started = datetime.now(timezone.utc)
            allowed_specs = {
                s.name: s for s in registry.tools_for_agent(agent_slug, tenant.role)
            }
            planned = [
                (name, args)
                for name, args in agent_tool_plan.get(agent_slug, [])
                if name in allowed_specs
            ]

            per_agent_results: Dict[str, Any] = {}
            for tool_name, raw_args in planned:
                outcome = await registry.execute(
                    tool_name=tool_name,
                    tenant=tenant,
                    db=db,
                    raw_args=raw_args,
                )
                per_agent_results[tool_name] = outcome.output
                tool_traces.append(
                    {
                        "agent_slug": agent_slug,
                        "tool_name": outcome.tool_name,
                        "input_args": outcome.input_args,
                        "output_summary": outcome.output,
                        "duration_ms": outcome.duration_ms,
                        "status": outcome.status,
                    }
                )
                if outcome.status == "success" and outcome.output.get("has_proposal"):
                    pending_proposals.append(
                        {
                            "requested_by_agent": agent_slug,
                            "action_type": outcome.output["action_type"],
                            "title": outcome.output["title"],
                            "summary": outcome.output["summary"],
                            "proposed_payload": outcome.output["proposed_payload"],
                        }
                    )

            completed = datetime.now(timezone.utc)
            agent_outputs[agent_slug] = per_agent_results
            task_records.append(
                {
                    "agent_slug": agent_slug,
                    "input_payload": {"user_message": state["user_message"]},
                    "output_payload": per_agent_results,
                    "status": "completed",
                    "started_at": started,
                    "completed_at": completed,
                }
            )
            cards.extend(_build_cards_for_agent(agent_slug, per_agent_results))

        return {
            "agent_outputs": agent_outputs,
            "task_records": task_records,
            "tool_traces": tool_traces,
            "cards": cards,
            "pending_proposals": pending_proposals,
        }

    async def executive_synthesizer(state: AgentGraphState) -> Dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        freshness_ist = now_utc.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")

        user_prompt = (
            f"Data freshness timestamp: {freshness_ist} (UTC: {now_utc.isoformat()})\n"
            f"Business Role: {tenant.role.value}\n"
            f"User request:\n{wrap_untrusted_block('user_message', state['user_message'])}\n\n"
            f"Verified tool outputs:\n{wrap_untrusted_block('tool_outputs', state['agent_outputs'])}\n\n"
            "Write a concise, well-structured answer in INR (₹) separating measured facts from hypotheses/recommendations. "
            "If a proposal was created (Purchase Order or Marketing Campaign), state clearly that it is Pending Human Approval and has NOT been executed yet."
        )

        try:
            synth_res = await asyncio.wait_for(
                llm.synthesize(
                    system_prompt=EXECUTIVE_SYNTHESIZER_SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                ),
                timeout=10.0,
            )
        except Exception as exc:
            provider_name, model_name = (
                llm.active_provider_info()
                if hasattr(llm, "active_provider_info")
                else ("gemini", "fallback")
            )
            synth_res = LLMTextResult(
                text="",
                usage=LLMCallUsage(provider=provider_name, model_name=model_name),
                used_fallback=True,
                error=f"{type(exc).__name__}: {exc}",
            )

        usage_events = list(state.get("usage_events", []))
        if synth_res.usage.total_tokens > 0:
            usage_events.append(
                {
                    "provider": synth_res.usage.provider,
                    "model_name": synth_res.usage.model_name,
                    "prompt_tokens": synth_res.usage.prompt_tokens,
                    "completion_tokens": synth_res.usage.completion_tokens,
                    "total_tokens": synth_res.usage.total_tokens,
                }
            )

        if synth_res.used_fallback or not synth_res.text.strip():
            reason = synth_res.error or "AI provider unavailable"
            reply = _build_deterministic_fallback_reply(
                agent_outputs=state["agent_outputs"],
                freshness_ist=freshness_ist,
                reason=reason,
            )
            return {
                "final_response": reply,
                "usage_events": usage_events,
                "used_fallback": True,
                "error_message": synth_res.error or state.get("error_message"),
            }

        return {
            "final_response": synth_res.text.strip(),
            "usage_events": usage_events,
            "used_fallback": state.get("used_fallback", False),
        }

    workflow = StateGraph(AgentGraphState)
    workflow.add_node("executive_router", executive_router)
    workflow.add_node("specialized_workers", specialized_workers)
    workflow.add_node("executive_synthesizer", executive_synthesizer)

    workflow.add_edge(START, "executive_router")
    workflow.add_edge("executive_router", "specialized_workers")
    workflow.add_edge("specialized_workers", "executive_synthesizer")
    workflow.add_edge("executive_synthesizer", END)

    return workflow.compile()
