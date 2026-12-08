from decimal import Decimal

import httpx
import pytest


@pytest.mark.asyncio
async def test_api_health_and_isolated_demo_store_end_to_end(
    client: httpx.AsyncClient,
) -> None:
    # 1. Lightweight cold-start warm-up health endpoints
    for path in ("/api/health", "/api/v1/health"):
        res = await client.get(path)
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

    # 2. Create a separate real user & real store first
    real_reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Real Owner",
            "email": "realowner@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert real_reg.status_code == 201
    real_token = real_reg.json()["tokens"]["access_token"]
    assert real_reg.json()["is_demo"] is False

    real_biz = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {real_token}"},
        json={
            "name": "Real Private Store",
            "gstin": "27AAACP9999A1Z5",
            "default_branch_name": "Main",
        },
    )
    assert real_biz.status_code == 201
    real_biz_id = real_biz.json()["id"]
    real_headers = {
        "Authorization": f"Bearer {real_token}",
        "X-Business-ID": real_biz_id,
    }
    await client.post(
        "/api/v1/inventory/products",
        headers=real_headers,
        json={
            "sku": "SECRET-REAL-SKU",
            "name": "Real Owner Secret Item",
            "cost_price": "100.00",
            "selling_price": "150.00",
            "tax_rate": "5.00",
            "opening_stock": "10.000",
        },
    )

    # 3. 1-Click Demo Login creates/returns strictly isolated Sharma Kirana & General Store
    demo_res = await client.post("/api/v1/auth/demo-login")
    assert demo_res.status_code == 200, demo_res.text
    demo_data = demo_res.json()
    assert demo_data["is_demo"] is True
    assert demo_data["user"]["email"] == "demo@easybiz.in"
    demo_token = demo_data["tokens"]["access_token"]

    biz_list_res = await client.get(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {demo_token}"},
    )
    assert biz_list_res.status_code == 200
    demo_businesses = biz_list_res.json()
    assert len(demo_businesses) == 1
    assert demo_businesses[0]["name"] == "Sharma Kirana & General Store"
    demo_biz_id = demo_businesses[0]["id"]
    demo_headers = {
        "Authorization": f"Bearer {demo_token}",
        "X-Business-ID": demo_biz_id,
    }

    # Calling demo-login again is idempotent (still 1 demo business, same id)
    demo_res_2 = await client.post("/api/v1/auth/demo-login")
    assert demo_res_2.status_code == 200
    assert (
        await client.get(
            "/api/v1/businesses",
            headers={
                "Authorization": f"Bearer {demo_res_2.json()['tokens']['access_token']}"
            },
        )
    ).json()[0]["id"] == demo_biz_id

    # 4. Verify sample inventory, GST billing, sales history, and pending AI approval
    prods = (
        await client.get("/api/v1/inventory/products", headers=demo_headers)
    ).json()
    assert len(prods) == 6
    assert all(p["sku"] != "SECRET-REAL-SKU" for p in prods)
    low_stock_skus = {p["sku"] for p in prods if p["is_low_stock"]}
    assert {"ATTA_5KG", "TOOR_1KG"}.issubset(low_stock_skus)

    sales = (await client.get("/api/v1/sales?limit=20", headers=demo_headers)).json()
    assert len(sales) == 4

    summary = (
        await client.get("/api/v1/finance/reports/summary", headers=demo_headers)
    ).json()
    assert Decimal(summary["receivables"]["total_outstanding"]) > Decimal("0")
    assert Decimal(summary["gst_summary"]["net_gst_liability"]) > Decimal("0")

    approvals = (
        await client.get("/api/v1/approvals?status=pending", headers=demo_headers)
    ).json()
    assert len(approvals) == 1
    assert approvals[0]["action_type"] == "create_purchase_order"
    po_payload = approvals[0]["proposed_payload"]
    assert po_payload["supplier_name"] == "Gopal Traders"
    assert Decimal(po_payload["estimated_total"]) == Decimal("4027.80")
    assert len(po_payload["items"]) == 2
    assert po_payload["items"][0]["product_name"] == "Aashirvaad Atta - 5 kg"
    assert Decimal(po_payload["items"][0]["line_total"]) > Decimal("0")

    # Approve the seeded AI PO proposal end-to-end
    approve_res = await client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/approve",
        headers=demo_headers,
    )
    assert approve_res.status_code == 200, approve_res.text
    assert approve_res.json()["status"] == "executed"
    assert approve_res.json()["executed_entity_type"] == "purchase_order"

    # 5. Store Settings: Demo store is read-only (403); Real owner store can update (200)
    demo_patch = await client.patch(
        f"/api/v1/businesses/{demo_biz_id}",
        headers=demo_headers,
        json={"name": "Hacked Demo Store"},
    )
    assert demo_patch.status_code == 403

    real_patch = await client.patch(
        f"/api/v1/businesses/{real_biz_id}",
        headers=real_headers,
        json={"name": "Real Private Store Updated", "address": "Maharashtra (27)"},
    )
    assert real_patch.status_code == 200, real_patch.text
    assert real_patch.json()["name"] == "Real Private Store Updated"
    assert real_patch.json()["address"] == "Maharashtra (27)"

    # 6. AI chat returns structured non-empty reply & low-stock insights
    ai_res = await client.post(
        "/api/v1/ai/chat",
        headers=demo_headers,
        json={"message": "Check low-stock items"},
    )
    assert ai_res.status_code == 200, ai_res.text
    assert len(ai_res.json()["reply"].strip()) > 0
    assert "inventory_agent" in ai_res.json()["agents_used"]

    # 7. Strict cross-tenant isolation in both directions (403 Forbidden)
    assert (
        await client.get(
            "/api/v1/inventory/products",
            headers={"Authorization": f"Bearer {demo_token}", "X-Business-ID": real_biz_id},
        )
    ).status_code == 403
    assert (
        await client.get(
            "/api/v1/inventory/products",
            headers={"Authorization": f"Bearer {real_token}", "X-Business-ID": demo_biz_id},
        )
    ).status_code == 403
