from decimal import Decimal
from typing import Dict, List
import uuid

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import (
    LLMCallUsage,
    LLMRouterResult,
    LLMTextResult,
    heuristic_route_agents,
)
from app.api.v1.ai import get_llm_adapter
from app.main import app as fastapi_app
from app.models.agents import NotificationEvent
from app.models.inventory import MovementType, StockBalance, StockMovement
from app.models.membership import Membership, MembershipRole
from app.models.procurement import PurchaseOrder


class Phase5MockLLM:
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
            reasoning="Mocked Phase 5 router",
            usage=LLMCallUsage(
                provider="gemini",
                model_name="gemini-3.5-flash-lite",
                prompt_tokens=30,
                completion_tokens=10,
                total_tokens=40,
            ),
        )

    async def synthesize(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMTextResult:
        return LLMTextResult(
            text=f"Executive Summary:\n{user_prompt[:300]}",
            usage=LLMCallUsage(
                provider="gemini",
                model_name="gemini-3.5-flash-lite",
                prompt_tokens=80,
                completion_tokens=40,
                total_tokens=120,
            ),
        )


async def _setup_tenant(
    client: httpx.AsyncClient, email: str, biz_name: str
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
            "gstin": "24AAACP1234A1Z5",
            "default_branch_name": "Main Branch",
        },
    )
    assert biz.status_code == 201, biz.text
    biz_id = biz.json()["id"]
    return {"Authorization": f"Bearer {token}", "X-Business-ID": biz_id}, biz_id


@pytest.mark.asyncio
async def test_workflow_a_approval_idempotency_and_po_receive(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    fastapi_app.dependency_overrides[get_llm_adapter] = lambda: Phase5MockLLM()
    try:
        headers, _ = await _setup_tenant(
            client, "p5owner@example.com", "Phase5 Store"
        )

        # Verify all 8 agent definitions are seeded
        agents_res = await client.get("/api/v1/agents", headers=headers)
        assert agents_res.status_code == 200
        slugs = {a["slug"] for a in agents_res.json()}
        assert {
            "executive_agent",
            "inventory_agent",
            "finance_agent",
            "sales_agent",
            "supplier_agent",
            "customer_agent",
            "marketing_agent",
            "bi_agent",
        }.issubset(slugs)

        # Create low-stock product (stock=2, reorder_level=10) & supplier with price link
        prod = (
            await client.post(
                "/api/v1/inventory/products",
                headers=headers,
                json={
                    "sku": "SUGAR-5KG",
                    "name": "Refined Sugar 5kg",
                    "cost_price": "200.00",
                    "selling_price": "240.00",
                    "tax_rate": "5.00",
                    "reorder_level": "10.000",
                    "opening_stock": "2.000",
                },
            )
        ).json()

        sup = (
            await client.post(
                "/api/v1/suppliers",
                headers=headers,
                json={"name": "Ganesh Agro Distributors"},
            )
        ).json()

        link_res = await client.post(
            f"/api/v1/suppliers/{sup['id']}/products",
            headers=headers,
            json={
                "product_id": prod["id"],
                "supplier_sku": "GA-SUG-5",
                "unit_cost": "195.00",
                "lead_time_days": 2,
                "is_preferred": True,
            },
        )
        assert link_res.status_code == 201

        # 1. Run Workflow A -> must create pending approval WITHOUT creating PO yet
        wf_res = await client.post(
            "/api/v1/ai/workflows/low-stock-purchasing", headers=headers
        )
        assert wf_res.status_code == 200, wf_res.text
        wf_data = wf_res.json()
        assert len(wf_data["approvals_created"]) == 1
        approval = wf_data["approvals_created"][0]
        assert approval["status"] == "pending"
        assert approval["action_type"] == "create_purchase_order"

        # Confirm zero purchase orders exist before approval
        assert (await db_session.execute(select(PurchaseOrder))).scalars().all() == []

        # 2. Approve proposal -> creates PO atomically & marks approval 'executed'
        app_res1 = await client.post(
            f"/api/v1/approvals/{approval['id']}/approve",
            headers=headers,
            json={"review_notes": "Approved for morning delivery"},
        )
        assert app_res1.status_code == 200, app_res1.text
        assert app_res1.json()["status"] == "executed"
        assert app_res1.json()["executed_entity_type"] == "purchase_order"
        po_id = app_res1.json()["executed_entity_id"]

        # 3. Calling approve a second time is idempotent (still only 1 PO)
        app_res2 = await client.post(
            f"/api/v1/approvals/{approval['id']}/approve",
            headers=headers,
        )
        assert app_res2.status_code == 200
        assert app_res2.json()["executed_entity_id"] == po_id

        pos = (await db_session.execute(select(PurchaseOrder))).scalars().all()
        assert len(pos) == 1
        assert pos[0].status.value == "approved"

        # 4. Receive PO -> atomically records 'purchase_in' & increases stock_balances
        rec_res = await client.post(
            f"/api/v1/purchase-orders/{po_id}/receive", headers=headers
        )
        assert rec_res.status_code == 200, rec_res.text
        assert rec_res.json()["status"] == "received"

        # Proposed quantity = (10 * 2) - 2 = 18.000; 2.000 + 18.000 = 20.000
        bal = (
            await db_session.execute(
                select(StockBalance).where(StockBalance.product_id == prod["id"])
            )
        ).scalar_one()
        assert bal.quantity == Decimal("20.000")

        pin_moves = (
            await db_session.execute(
                select(StockMovement).where(
                    StockMovement.product_id == prod["id"],
                    StockMovement.movement_type == MovementType.PURCHASE_IN,
                )
            )
        ).scalars().all()
        assert len(pin_moves) == 1
        assert pin_moves[0].quantity_delta == Decimal("18.000")
    finally:
        fastapi_app.dependency_overrides.pop(get_llm_adapter, None)


@pytest.mark.asyncio
async def test_workflows_b_c_d_cashier_forbidden_and_cross_tenant_isolation(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    fastapi_app.dependency_overrides[get_llm_adapter] = lambda: Phase5MockLLM()
    try:
        headers_a, biz_a_id = await _setup_tenant(
            client, "p5a@example.com", "Tenant A Ops"
        )
        headers_b, _ = await _setup_tenant(
            client, "p5b@example.com", "Tenant B Ops"
        )

        # Create customer on Tenant A with no recent purchases -> eligible for Workflow C
        await client.post(
            "/api/v1/customers",
            headers=headers_a,
            json={"name": "Dormant Customer", "phone": "+919876543210"},
        )

        # Workflow C: Customer retention -> pending send_marketing_campaign
        wf_c = await client.post(
            "/api/v1/ai/workflows/customer-retention", headers=headers_a
        )
        assert wf_c.status_code == 200, wf_c.text
        approvals = wf_c.json()["approvals_created"]
        assert len(approvals) == 1
        camp_approval_id = approvals[0]["id"]
        assert approvals[0]["action_type"] == "send_marketing_campaign"

        # Register a second user and grant them CASHIER role on Business A
        cashier_reg = await client.post(
            "/api/v1/auth/register",
            json={
                "name": "Cashier User",
                "email": "cashier@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert cashier_reg.status_code == 201
        cashier_id = uuid.UUID(cashier_reg.json()["user"]["id"])
        cashier_token = cashier_reg.json()["tokens"]["access_token"]
        db_session.add(
            Membership(
                user_id=cashier_id,
                business_id=uuid.UUID(biz_a_id),
                role=MembershipRole.CASHIER,
                is_active=True,
            )
        )
        await db_session.commit()

        cashier_headers = {
            "Authorization": f"Bearer {cashier_token}",
            "X-Business-ID": biz_a_id,
        }

        # Cashier attempting to approve or reject must get 403 Forbidden
        cashier_approve = await client.post(
            f"/api/v1/approvals/{camp_approval_id}/approve",
            headers=cashier_headers,
        )
        assert cashier_approve.status_code == 403

        # Cross-tenant isolation: Tenant B cannot view or approve Tenant A's approval
        assert (
            await client.get("/api/v1/approvals", headers=headers_b)
        ).json() == []
        assert (
            await client.post(
                f"/api/v1/approvals/{camp_approval_id}/approve",
                headers=headers_b,
            )
        ).status_code == 404
        assert (
            await client.post(
                f"/api/v1/approvals/{camp_approval_id}/reject",
                headers=headers_b,
            )
        ).status_code == 404

        # Owner approves campaign -> logs simulated NotificationEvent
        owner_approve = await client.post(
            f"/api/v1/approvals/{camp_approval_id}/approve",
            headers=headers_a,
        )
        assert owner_approve.status_code == 200
        assert owner_approve.json()["status"] == "executed"
        events = (await db_session.execute(select(NotificationEvent))).scalars().all()
        assert len(events) == 1
        assert events[0].channel == "whatsapp_simulated"

        # Workflow B (daily-report) & Workflow D (profit-decline)
        wf_b = await client.post(
            "/api/v1/ai/workflows/daily-report", headers=headers_a
        )
        assert wf_b.status_code == 200
        assert "bi_agent" in wf_b.json()["agents_used"]

        wf_d = await client.post(
            "/api/v1/ai/workflows/profit-decline", headers=headers_a
        )
        assert wf_d.status_code == 200
        assert "bi_agent" in wf_d.json()["agents_used"]
    finally:
        fastapi_app.dependency_overrides.pop(get_llm_adapter, None)
