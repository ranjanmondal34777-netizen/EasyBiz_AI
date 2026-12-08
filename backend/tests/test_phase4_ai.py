import json
from typing import Dict, List

import httpx
import pytest

from app.agents.llm import (
    LLMCallUsage,
    LLMRouterResult,
    LLMTextResult,
    heuristic_route_agents,
)
from app.api.v1.ai import get_llm_adapter
from app.main import app as fastapi_app


class MockLLMAdapter:
    """Deterministic mocked LLM adapter for fast offline integration tests."""

    def is_configured(self) -> bool:
        return True

    async def route_intent(
        self,
        *,
        user_message: str,
        permitted_agents: List[str],
        conversation_history: List[Dict[str, str]],
    ) -> LLMRouterResult:
        selected = heuristic_route_agents(user_message, permitted_agents)
        return LLMRouterResult(
            agents=selected,
            reasoning="Mocked Executive routing",
            usage=LLMCallUsage(
                provider="gemini",
                model_name="gemini-3.5-flash-lite",
                prompt_tokens=40,
                completion_tokens=15,
                total_tokens=55,
            ),
        )

    async def synthesize(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMTextResult:
        # Echo verified facts summary cleanly from user_prompt
        return LLMTextResult(
            text=f"Verified Business Insights (₹):\n{user_prompt[:350]}",
            usage=LLMCallUsage(
                provider="gemini",
                model_name="gemini-3.5-flash-lite",
                prompt_tokens=120,
                completion_tokens=60,
                total_tokens=180,
            ),
        )


class FailingLLMAdapter:
    """Simulates provider timeout / outage to verify graceful offline fallback."""

    def is_configured(self) -> bool:
        return True

    async def route_intent(
        self,
        *,
        user_message: str,
        permitted_agents: List[str],
        conversation_history: List[Dict[str, str]],
    ) -> LLMRouterResult:
        return LLMRouterResult(
            agents=heuristic_route_agents(user_message, permitted_agents),
            reasoning="Fallback after provider timeout",
            used_fallback=True,
            error="TimeoutError: simulated provider timeout",
        )

    async def synthesize(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMTextResult:
        return LLMTextResult(
            text="",
            usage=LLMCallUsage(provider="gemini", model_name="gemini-3.5-flash-lite"),
            used_fallback=True,
            error="TimeoutError: simulated provider timeout",
        )


async def _setup_tenant(
    client: httpx.AsyncClient, email: str, biz_name: str, gstin: str
) -> tuple[dict, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": f"{biz_name} Owner",
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["tokens"]["access_token"]

    biz = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": biz_name,
            "gstin": gstin,
            "default_branch_name": "Main Branch",
        },
    )
    assert biz.status_code == 201, biz.text
    biz_id = biz.json()["id"]
    return {"Authorization": f"Bearer {token}", "X-Business-ID": biz_id}, biz_id


@pytest.mark.asyncio
async def test_agent_routing_persistence_and_traces(
    client: httpx.AsyncClient,
) -> None:
    fastapi_app.dependency_overrides[get_llm_adapter] = lambda: MockLLMAdapter()
    try:
        headers, _ = await _setup_tenant(
            client, "ai1@example.com", "AI Kirana", "24AAACP1234A1Z5"
        )

        # Verify agent definitions seeded
        agents_res = await client.get("/api/v1/agents", headers=headers)
        assert agents_res.status_code == 200
        slugs = {a["slug"] for a in agents_res.json()}
        assert {
            "executive_agent",
            "inventory_agent",
            "finance_agent",
            "sales_agent",
        }.issubset(slugs)

        # Create a low-stock product
        await client.post(
            "/api/v1/inventory/products",
            headers=headers,
            json={
                "sku": "TEA-250",
                "name": "Assam Tea 250g",
                "selling_price": "140.00",
                "reorder_level": "10.000",
                "opening_stock": "3.000",
            },
        )

        # 1. Stock question -> routes to inventory_agent
        chat1 = await client.post(
            "/api/v1/ai/chat",
            headers=headers,
            json={
                "message": "Check low stock products",
                "conversation_id": "conv-test-1",
            },
        )
        assert chat1.status_code == 200, chat1.text
        body1 = chat1.json()
        assert body1["agents_used"] == ["inventory_agent"]
        assert body1["total_tokens"] == 235
        assert body1["used_fallback"] is False
        assert len(body1["cards"]) == 1
        assert body1["cards"][0]["type"] == "inventory_summary"

        # Inspect trace
        trace1 = await client.get(
            f"/api/v1/agents/runs/{body1['run_id']}", headers=headers
        )
        assert trace1.status_code == 200
        t_data = trace1.json()
        assert len(t_data["tasks"]) == 1
        assert t_data["tasks"][0]["agent_slug"] == "inventory_agent"
        tool_names = {tc["tool_name"] for tc in t_data["tool_calls"]}
        assert "get_low_stock_products" in tool_names
        assert len(t_data["usage"]) == 2

        # 2. Finance question -> routes to finance_agent
        chat2 = await client.post(
            "/api/v1/ai/chat",
            headers=headers,
            json={
                "message": "Show unpaid invoices and profit",
                "conversation_id": "conv-test-1",
            },
        )
        assert chat2.status_code == 200
        assert chat2.json()["agents_used"] == ["finance_agent"]

        # Verify conversation history returns both turns (4 messages)
        hist = await client.get(
            "/api/v1/ai/conversations/conv-test-1", headers=headers
        )
        assert hist.status_code == 200
        assert len(hist.json()["messages"]) == 4
    finally:
        fastapi_app.dependency_overrides.pop(get_llm_adapter, None)


@pytest.mark.asyncio
async def test_ai_cross_tenant_isolation(client: httpx.AsyncClient) -> None:
    fastapi_app.dependency_overrides[get_llm_adapter] = lambda: MockLLMAdapter()
    try:
        headers_a, _ = await _setup_tenant(
            client, "aia@example.com", "Tenant A AI", "24AAACP1234A1Z5"
        )
        headers_b, _ = await _setup_tenant(
            client, "aib@example.com", "Tenant B AI", "27AAACP1234A1Z5"
        )

        # Tenant A has product A
        await client.post(
            "/api/v1/inventory/products",
            headers=headers_a,
            json={
                "sku": "A-PROD",
                "name": "Tenant A Rice",
                "selling_price": "80.00",
                "reorder_level": "10.000",
                "opening_stock": "2.000",
            },
        )

        # Tenant B has secret low-stock product and secret unpaid invoice
        await client.post(
            "/api/v1/inventory/products",
            headers=headers_b,
            json={
                "sku": "B-SECRET",
                "name": "Tenant B Secret Sugar",
                "selling_price": "50.00",
                "reorder_level": "20.000",
                "opening_stock": "1.000",
            },
        )
        cust_b = (
            await client.post(
                "/api/v1/customers",
                headers=headers_b,
                json={"name": "Secret B Customer"},
            )
        ).json()
        inv_b = (
            await client.post(
                "/api/v1/invoices",
                headers=headers_b,
                json={
                    "customer_id": cust_b["id"],
                    "place_of_supply_state": "27",
                    "items": [
                        {
                            "description": "Secret B Item",
                            "quantity": "1.000",
                            "unit_price": "9999.00",
                            "tax_rate": "18.00",
                        }
                    ],
                },
            )
        ).json()
        await client.post(
            f"/api/v1/invoices/{inv_b['id']}/finalize", headers=headers_b
        )

        # Tenant A asks about low stock -> zero leakage of Tenant B
        res_a_stock = await client.post(
            "/api/v1/ai/chat",
            headers=headers_a,
            json={"message": "Check low stock products"},
        )
        assert res_a_stock.status_code == 200
        dumped_stock = json.dumps(res_a_stock.json())
        assert "Tenant A Rice" in dumped_stock
        assert "Tenant B Secret Sugar" not in dumped_stock

        # Tenant A asks about unpaid invoices -> zero leakage of Tenant B
        res_a_fin = await client.post(
            "/api/v1/ai/chat",
            headers=headers_a,
            json={"message": "Show unpaid invoices"},
        )
        assert res_a_fin.status_code == 200
        dumped_fin = json.dumps(res_a_fin.json())
        assert "Secret B Customer" not in dumped_fin
        assert "9999" not in dumped_fin

        # Tenant B cannot read Tenant A's agent run trace
        cross_run = await client.get(
            f"/api/v1/agents/runs/{res_a_stock.json()['run_id']}",
            headers=headers_b,
        )
        assert cross_run.status_code == 404
    finally:
        fastapi_app.dependency_overrides.pop(get_llm_adapter, None)


@pytest.mark.asyncio
async def test_ai_graceful_fallback_on_provider_error(
    client: httpx.AsyncClient,
) -> None:
    fastapi_app.dependency_overrides[get_llm_adapter] = lambda: FailingLLMAdapter()
    try:
        headers, _ = await _setup_tenant(
            client, "aifallback@example.com", "Fallback Shop", "24AAACP1234A1Z5"
        )
        await client.post(
            "/api/v1/inventory/products",
            headers=headers,
            json={
                "sku": "OIL-1L",
                "name": "Groundnut Oil 1L",
                "selling_price": "190.00",
                "reorder_level": "8.000",
                "opening_stock": "2.000",
            },
        )

        res = await client.post(
            "/api/v1/ai/chat",
            headers=headers,
            json={"message": "Check low stock products and profit"},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["used_fallback"] is True
        assert "offline-safe mode" in data["reply"].lower()
        assert "Groundnut Oil 1L" in data["reply"]
    finally:
        fastapi_app.dependency_overrides.pop(get_llm_adapter, None)
