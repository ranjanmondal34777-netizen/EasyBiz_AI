from typing import AsyncGenerator, Dict, List
import uuid

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm import (
    LLMCallUsage,
    LLMRouterResult,
    LLMTextResult,
    heuristic_route_agents,
)
from app.api.v1.ai import get_llm_adapter
from app.config.settings import Settings
from app.core.logging import sanitize_sensitive_data
from app.database.session import get_db
from app.main import app as fastapi_app
from app.models.audit_log import AuditLog
from app.models.membership import Membership, MembershipRole
from app.repositories.audit_repo import AuditRepository


class Phase6MockLLM:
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
            reasoning="Phase 6 mock router",
            usage=LLMCallUsage(
                provider="gemini",
                model_name="gemini-3.5-flash-lite",
                prompt_tokens=10,
                completion_tokens=5,
                total_tokens=15,
            ),
        )

    async def synthesize(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMTextResult:
        return LLMTextResult(
            text="Phase 6 verified response.",
            usage=LLMCallUsage(
                provider="gemini",
                model_name="gemini-3.5-flash-lite",
                prompt_tokens=20,
                completion_tokens=10,
                total_tokens=30,
            ),
        )


async def _register_user(
    client: httpx.AsyncClient, name: str, email: str
) -> dict:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


async def _setup_tenant(
    client: httpx.AsyncClient, email: str, biz_name: str
) -> tuple[dict, str]:
    reg = await _register_user(client, f"{biz_name} Owner", email)
    token = reg["tokens"]["access_token"]
    biz_res = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": biz_name,
            "gstin": "24AAACP1234A1Z5",
            "default_branch_name": "Main Branch",
        },
    )
    assert biz_res.status_code == 201, biz_res.text
    biz_id = biz_res.json()["id"]
    return {"Authorization": f"Bearer {token}", "X-Business-ID": biz_id}, biz_id


@pytest.mark.asyncio
async def test_health_probes_security_headers_and_secret_hygiene(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. Liveness & Readiness probes + security headers + X-Request-ID
    live_res = await client.get("/health/live", headers={"X-Request-ID": "req-live-1"})
    assert live_res.status_code == 200
    assert live_res.json()["status"] == "alive"
    assert live_res.headers["X-Request-ID"] == "req-live-1"
    assert live_res.headers["X-Content-Type-Options"] == "nosniff"
    assert live_res.headers["X-Frame-Options"] == "DENY"
    assert (
        live_res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    )
    assert "camera=()" in live_res.headers["Permissions-Policy"]

    ready_res = await client.get("/health/ready")
    assert ready_res.status_code == 200
    assert ready_res.json()["dependencies"]["database"] == "ok"
    assert ready_res.headers["X-Request-ID"]

    # 2. Readiness returns 503 if database check fails
    class BrokenDB:
        async def execute(self, *_args, **_kwargs):
            raise RuntimeError("DB unreachable")

    async def broken_get_db() -> AsyncGenerator[BrokenDB, None]:
        yield BrokenDB()

    prev_override = fastapi_app.dependency_overrides.get(get_db)
    fastapi_app.dependency_overrides[get_db] = broken_get_db
    try:
        unready_res = await client.get("/health/ready")
        assert unready_res.status_code == 503
        assert unready_res.json()["status"] == "unready"
        assert unready_res.json()["dependencies"]["database"] == "unavailable"
    finally:
        if prev_override is not None:
            fastapi_app.dependency_overrides[get_db] = prev_override

    # 3. Production fails fast if JWT_SECRET is insecure or short
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET="replace_with_secure_random_value",
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET="too-short-secret",
        )
    prod_settings = Settings(
        _env_file=None,
        APP_ENV="production",
        JWT_SECRET="a_very_strong_random_production_secret_key_with_64_characters_1234",
        DATABASE_URL="postgresql://user:pass@ep-cool.aws.neon.tech/neondb?sslmode=require",
        REDIS_URL="",
    )
    assert prod_settings.APP_SECRET_KEY.startswith("a_very_strong")
    assert prod_settings.DATABASE_URL == (
        "postgresql+psycopg://user:pass@ep-cool.aws.neon.tech/neondb?sslmode=require"
    )
    assert (
        Settings(
            _env_file=None,
            DATABASE_URL="postgres://user:pass@host/neondb?sslmode=require",
        ).DATABASE_URL
        == "postgresql+psycopg://user:pass@host/neondb?sslmode=require"
    )

    # 3b. Readiness returns 200 OK when Redis is intentionally empty (Render / Redis-optional mode)
    monkeypatch.setattr("app.main.get_settings", lambda: prod_settings)
    no_redis_ready = await client.get("/health/ready")
    assert no_redis_ready.status_code == 200
    assert no_redis_ready.json()["status"] == "ok"
    assert no_redis_ready.json()["dependencies"]["database"] == "ok"
    assert no_redis_ready.json()["dependencies"]["redis"] == "not_configured"

    # 4. Log & audit detail sanitization redacts passwords, tokens, and API keys
    dirty = {
        "password": "MyPlainPassword!",
        "api_key": "AIzaSyExampleKeyValue1234567890",
        "note": "Authorization: Bearer abc.def.ghi",
        "safe": "hello",
    }
    cleaned = sanitize_sensitive_data(dirty)
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["api_key"] == "[REDACTED]"
    assert "abc.def.ghi" not in cleaned["note"]
    assert cleaned["safe"] == "hello"

    audit = AuditRepository(db_session)
    await audit.append(
        action="security.test",
        entity_type="system",
        details=dirty,
    )
    await db_session.commit()
    row = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "security.test")
        )
    ).scalar_one()
    assert row.details["password"] == "[REDACTED]"
    assert row.details["api_key"] == "[REDACTED]"


@pytest.mark.asyncio
async def test_auth_and_ai_rate_limiting_returns_429(
    client: httpx.AsyncClient,
) -> None:
    # 1. Auth endpoints rate-limited at 10 req/min per IP
    # Register 1 user (consumes 1 auth slot), then attempt 9 more logins (= 10 total)
    await _register_user(client, "Rate Test", "ratetest@example.com")
    for _ in range(9):
        res = await client.post(
            "/api/v1/auth/login",
            json={"email": "ratetest@example.com", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    # 11th auth call within window must return 429 Too Many Requests
    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": "ratetest@example.com", "password": "WrongPassword!"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limit_exceeded"
    assert int(blocked.headers["Retry-After"]) >= 1

    # 2. AI endpoint rate-limited at 20 req/min per business/user
    # Reset auth rate limit via new client IP header
    reg_res = await client.post(
        "/api/v1/auth/register",
        headers={"X-Forwarded-For": "10.0.0.50"},
        json={
            "name": "AI Quota Owner",
            "email": "aiquota@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg_res.status_code == 201
    token = reg_res.json()["tokens"]["access_token"]
    biz = (
        await client.post(
            "/api/v1/businesses",
            headers={"Authorization": f"Bearer {token}"},
            json={"name": "AI Quota Biz", "default_branch_name": "Main"},
        )
    ).json()
    headers = {"Authorization": f"Bearer {token}", "X-Business-ID": biz["id"]}

    fastapi_app.dependency_overrides[get_llm_adapter] = lambda: Phase6MockLLM()
    try:
        for _ in range(20):
            ok_res = await client.post(
                "/api/v1/ai/chat",
                headers=headers,
                json={"message": "How are sales?"},
            )
            assert ok_res.status_code == 200
        ai_blocked = await client.post(
            "/api/v1/ai/chat",
            headers=headers,
            json={"message": "One too many"},
        )
        assert ai_blocked.status_code == 429
        assert ai_blocked.json()["error"]["code"] == "rate_limit_exceeded"
    finally:
        fastapi_app.dependency_overrides.pop(get_llm_adapter, None)


@pytest.mark.asyncio
async def test_cross_tenant_isolation_and_rbac_across_all_phases(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    fastapi_app.dependency_overrides[get_llm_adapter] = lambda: Phase6MockLLM()
    try:
        headers_a, biz_a_id = await _setup_tenant(
            client, "p6a@example.com", "Tenant A Sec"
        )
        headers_b, _ = await _setup_tenant(
            client, "p6b@example.com", "Tenant B Sec"
        )

        # Populate resources on Tenant A across Phases 2–5
        prod_a = (
            await client.post(
                "/api/v1/inventory/products",
                headers=headers_a,
                json={
                    "sku": "SEC-RICE-1",
                    "name": "Secured Rice",
                    "cost_price": "50.00",
                    "selling_price": "80.00",
                    "tax_rate": "5.00",
                    "reorder_level": "10.000",
                    "opening_stock": "5.000",
                },
            )
        ).json()

        sup_a = (
            await client.post(
                "/api/v1/suppliers",
                headers=headers_a,
                json={"name": "Tenant A Supplier"},
            )
        ).json()

        await client.post(
            f"/api/v1/suppliers/{sup_a['id']}/products",
            headers=headers_a,
            json={
                "product_id": prod_a["id"],
                "unit_cost": "48.00",
                "lead_time_days": 1,
                "is_preferred": True,
            },
        )

        sale_a = (
            await client.post(
                "/api/v1/sales",
                headers=headers_a,
                json={
                    "payment_method": "cash",
                    "items": [{"product_id": prod_a["id"], "quantity": "1.000"}],
                },
            )
        ).json()

        inv_a = (
            await client.post(
                "/api/v1/invoices",
                headers=headers_a,
                json={
                    "pricing_mode": "tax_exclusive",
                    "items": [
                        {
                            "description": "Service Fee",
                            "quantity": "1.000",
                            "unit_price": "500.00",
                            "tax_rate": "18.00",
                        }
                    ],
                },
            )
        ).json()

        # Run AI workflow A (low-stock purchasing) -> creates pending approval + agent run
        wf_res = (
            await client.post(
                "/api/v1/ai/workflows/low-stock-purchasing", headers=headers_a
            )
        ).json()
        run_a_id = wf_res["run_id"]
        approval_a_id = wf_res["approvals_created"][0]["id"]

        # Create a second approval to test owner approve -> PO creation
        po_res = (
            await client.post(
                "/api/v1/purchase-orders",
                headers=headers_a,
                json={
                    "supplier_id": sup_a["id"],
                    "items": [
                        {
                            "product_id": prod_a["id"],
                            "quantity": "5.000",
                            "unit_cost": "48.00",
                        }
                    ],
                },
            )
        ).json()

        # --- Cross-tenant isolation checks (Tenant B must NEVER access Tenant A data) ---
        assert (
            await client.get("/api/v1/inventory/products", headers=headers_b)
        ).json() == []
        assert (
            await client.get(f"/api/v1/sales/{sale_a['id']}", headers=headers_b)
        ).status_code == 404
        assert (
            await client.get(f"/api/v1/invoices/{inv_a['id']}", headers=headers_b)
        ).status_code == 404
        assert (
            await client.get(f"/api/v1/agents/runs/{run_a_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await client.post(
                f"/api/v1/approvals/{approval_a_id}/approve", headers=headers_b
            )
        ).status_code == 404
        assert (
            await client.post(
                f"/api/v1/purchase-orders/{po_res['id']}/receive",
                headers=headers_b,
            )
        ).status_code == 404
        # Tenant B spoofing X-Business-ID for Business A gets 403 Forbidden
        assert (
            await client.get(
                "/api/v1/finance/accounts",
                headers={
                    "Authorization": headers_b["Authorization"],
                    "X-Business-ID": biz_a_id,
                },
            )
        ).status_code == 403

        # --- RBAC enforcement checks (Cashier on Business A) ---
        cashier_reg = await _register_user(
            client, "Cashier Sec", "cashiersec@example.com"
        )
        cashier_id = uuid.UUID(cashier_reg["user"]["id"])
        cashier_token = cashier_reg["tokens"]["access_token"]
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

        # Cashier blocked (403) from sensitive write actions
        assert (
            await client.post(
                f"/api/v1/approvals/{approval_a_id}/approve",
                headers=cashier_headers,
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/invoices/{inv_a['id']}/finalize",
                headers=cashier_headers,
            )
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/inventory/movements",
                headers=cashier_headers,
                json={
                    "product_id": prod_a["id"],
                    "movement_type": "adjustment",
                    "quantity_delta": "2.000",
                    "notes": "Unauthorized adjustment",
                },
            )
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/suppliers",
                headers=cashier_headers,
                json={"name": "Unauthorized Supplier"},
            )
        ).status_code == 403

        # Cashier IS allowed to view products and create a POS sale
        assert (
            await client.get("/api/v1/inventory/products", headers=cashier_headers)
        ).status_code == 200
        cashier_sale = await client.post(
            "/api/v1/sales",
            headers=cashier_headers,
            json={
                "payment_method": "upi",
                "items": [{"product_id": prod_a["id"], "quantity": "1.000"}],
            },
        )
        assert cashier_sale.status_code == 201
    finally:
        fastapi_app.dependency_overrides.pop(get_llm_adapter, None)
