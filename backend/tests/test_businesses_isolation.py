import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog


async def _register_user(
    client: httpx.AsyncClient, name: str, email: str
) -> dict:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.asyncio
async def test_business_creation_creates_branch_owner_and_audit_log(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    auth = await _register_user(client, "Priya Patel", "priya@kirana.in")
    headers = {"Authorization": f"Bearer {auth['tokens']['access_token']}"}

    create_res = await client.post(
        "/api/v1/businesses",
        headers=headers,
        json={
            "name": "Patel Kirana Store",
            "business_type": "retail_grocery",
            "gstin": "24AAACP1234A1Z5",
            "address": "MG Road, Ahmedabad",
            "default_branch_name": "Main Store",
        },
    )
    assert create_res.status_code == 201, create_res.text
    biz = create_res.json()
    assert biz["name"] == "Patel Kirana Store"
    assert biz["currency"] == "INR"
    assert biz["timezone"] == "Asia/Kolkata"
    assert biz["role"] == "owner"
    assert len(biz["branches"]) == 1
    assert biz["branches"][0]["name"] == "Main Store"
    assert biz["branches"][0]["is_default"] is True

    # Verify audit log entry was written
    audit_rows = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "business.created")
        )
    ).scalars().all()
    assert len(audit_rows) == 1
    assert str(audit_rows[0].business_id) == biz["id"]

    # Verify GET /api/v1/businesses lists it
    list_res = await client.get("/api/v1/businesses", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # Verify GET /api/v1/businesses/{id} succeeds with matching X-Business-ID
    detail_res = await client.get(
        f"/api/v1/businesses/{biz['id']}",
        headers={**headers, "X-Business-ID": biz["id"]},
    )
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == biz["id"]


@pytest.mark.asyncio
async def test_cross_tenant_isolation_returns_403(
    client: httpx.AsyncClient,
) -> None:
    # User A registers and creates Business A
    auth_a = await _register_user(client, "User A", "usera@example.com")
    headers_a = {"Authorization": f"Bearer {auth_a['tokens']['access_token']}"}
    biz_a_res = await client.post(
        "/api/v1/businesses",
        headers=headers_a,
        json={"name": "Business A", "default_branch_name": "Branch A"},
    )
    assert biz_a_res.status_code == 201
    biz_a_id = biz_a_res.json()["id"]

    # User B registers and creates Business B
    auth_b = await _register_user(client, "User B", "userb@example.com")
    headers_b = {"Authorization": f"Bearer {auth_b['tokens']['access_token']}"}
    biz_b_res = await client.post(
        "/api/v1/businesses",
        headers=headers_b,
        json={"name": "Business B", "default_branch_name": "Branch B"},
    )
    assert biz_b_res.status_code == 201
    biz_b_id = biz_b_res.json()["id"]

    # User A tries to access User B's business_id with X-Business-ID set to Business B
    cross_res_1 = await client.get(
        f"/api/v1/businesses/{biz_b_id}",
        headers={**headers_a, "X-Business-ID": biz_b_id},
    )
    assert cross_res_1.status_code == 403

    # User A tries to access User B's business_id while passing their own X-Business-ID
    cross_res_2 = await client.get(
        f"/api/v1/businesses/{biz_b_id}",
        headers={**headers_a, "X-Business-ID": biz_a_id},
    )
    assert cross_res_2.status_code == 403


@pytest.mark.asyncio
async def test_invalid_gstin_returns_422_with_structured_message(
    client: httpx.AsyncClient,
) -> None:
    auth = await _register_user(client, "GST Test User", "gsttest@example.com")
    headers = {"Authorization": f"Bearer {auth['tokens']['access_token']}"}

    res = await client.post(
        "/api/v1/businesses",
        headers=headers,
        json={
            "name": "Invalid GST Store",
            "business_type": "retail_grocery",
            "gstin": "12345",
            "default_branch_name": "Main Branch",
        },
    )
    assert res.status_code == 422, res.text
    body = res.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"] == "Request validation failed"
    details = body["error"]["details"]
    assert isinstance(details, list) and len(details) >= 1
    assert "GSTIN" in details[0]["msg"]
