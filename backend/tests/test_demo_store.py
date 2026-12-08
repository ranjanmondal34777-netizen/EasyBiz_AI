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
    assert demo_businesses[0]["upi_id"] == "sharma.kirana@okaxis"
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
        json={
            "name": "Real Private Store Updated",
            "address": "Maharashtra (27)",
            "upi_id": "realstore@ybl",
        },
    )
    assert real_patch.status_code == 200, real_patch.text
    assert real_patch.json()["name"] == "Real Private Store Updated"
    assert real_patch.json()["address"] == "Maharashtra (27)"
    assert real_patch.json()["upi_id"] == "realstore@ybl"

    # 5b. Complete a UPI QR sale in Demo Store and verify receipt fields + stock deduction
    sugar_prod = next(p for p in prods if p["sku"] == "SUGAR_1KG")
    upi_sale_res = await client.post(
        "/api/v1/sales",
        headers=demo_headers,
        json={
            "payment_method": "upi",
            "discount_amount": "0.00",
            "notes": "UPI QR counter checkout",
            "items": [
                {
                    "product_id": sugar_prod["id"],
                    "quantity": "2.000",
                    "discount_amount": "0.00",
                }
            ],
        },
    )
    assert upi_sale_res.status_code == 201, upi_sale_res.text
    upi_sale = upi_sale_res.json()
    assert upi_sale["payment_method"] == "upi"
    assert Decimal(upi_sale["total_amount"]) > Decimal("0")
    assert Decimal(upi_sale["tax_amount"]) > Decimal("0")
    assert len(upi_sale["items"]) == 1
    assert upi_sale["items"][0]["sku"] == "SUGAR_1KG"

    # 5c. Credit (Udhaar) sale for Anita Das -> Khata ledger -> partial payment -> Receivables sync
    custs = (await client.get("/api/v1/customers", headers=demo_headers)).json()
    anita = next(c for c in custs if c["name"] == "Anita Das")
    anita_initial_bal = Decimal(anita["outstanding_balance"])
    assert anita_initial_bal > Decimal("0")

    tea_prod = next(p for p in prods if p["sku"] == "TEA_250G")
    summary_before = (
        await client.get("/api/v1/finance/reports/summary", headers=demo_headers)
    ).json()
    rec_before = Decimal(summary_before["receivables"]["total_outstanding"])

    credit_sale_res = await client.post(
        "/api/v1/sales",
        headers=demo_headers,
        json={
            "customer_id": anita["id"],
            "payment_method": "credit",
            "discount_amount": "0.00",
            "notes": "Anita Das monthly tea Udhaar",
            "items": [
                {
                    "product_id": tea_prod["id"],
                    "quantity": "2.000",
                    "discount_amount": "0.00",
                }
            ],
        },
    )
    assert credit_sale_res.status_code == 201, credit_sale_res.text
    credit_sale = credit_sale_res.json()
    credit_total = Decimal(credit_sale["total_amount"])
    assert credit_sale["payment_method"] == "credit"
    assert credit_total > Decimal("0")

    anita_detail = (
        await client.get(f"/api/v1/customers/{anita['id']}", headers=demo_headers)
    ).json()
    assert Decimal(anita_detail["outstanding_balance"]) == anita_initial_bal + credit_total
    assert Decimal(anita_detail["khata_summary"]["pos_credit_balance"]) == credit_total
    assert Decimal(anita_detail["khata_summary"]["invoice_due_balance"]) == anita_initial_bal
    assert any(
        e["entry_type"] == "credit_sale" and e["reference_number"] == credit_sale["sale_number"]
        for e in anita_detail["khata_entries"]
    )

    summary_after_credit = (
        await client.get("/api/v1/finance/reports/summary", headers=demo_headers)
    ).json()
    assert Decimal(summary_after_credit["receivables"]["total_outstanding"]) == rec_before + credit_total
    assert any(
        k["customer_id"] == anita["id"] and Decimal(k["pos_credit_balance"]) == credit_total
        for k in summary_after_credit["receivables"]["khata_customers"]
    )

    # Record partial payment (₹100.00) via UPI
    partial_amt = Decimal("100.00")
    pay_res = await client.post(
        f"/api/v1/customers/{anita['id']}/payments",
        headers=demo_headers,
        json={
            "amount": str(partial_amt),
            "payment_method": "upi",
            "notes": "Part payment via GPay",
        },
    )
    assert pay_res.status_code == 201, pay_res.text
    after_pay = pay_res.json()
    expected_rem = anita_initial_bal + credit_total - partial_amt
    assert Decimal(after_pay["outstanding_balance"]) == expected_rem
    assert Decimal(after_pay["khata_summary"]["total_paid"]) >= partial_amt
    assert any(e["entry_type"] == "payment" for e in after_pay["khata_entries"])

    # Verify Finance Receivables & balanced Trial Balance
    summary_after_pay = (
        await client.get("/api/v1/finance/reports/summary", headers=demo_headers)
    ).json()
    assert Decimal(summary_after_pay["receivables"]["total_outstanding"]) == rec_before + credit_total - partial_amt
    assert summary_after_pay["trial_balance_check"]["is_balanced"] is True

    # 5d. Sales Return (Customer Returned -> restocks inventory + reduces Credit Khata + keeps balanced)
    prods_before_ret = (
        await client.get("/api/v1/inventory/products", headers=demo_headers)
    ).json()
    tea_before_ret = Decimal(
        next(p for p in prods_before_ret if p["sku"] == "TEA_250G")["current_stock"]
    )
    sugar_before_ret = Decimal(
        next(p for p in prods_before_ret if p["sku"] == "SUGAR_1KG")["current_stock"]
    )
    oil_prod = next(p for p in prods_before_ret if p["sku"] == "OIL_1L")
    oil_before_wo = Decimal(oil_prod["current_stock"])

    ret_res = await client.post(
        f"/api/v1/sales/{credit_sale['id']}/return",
        headers=demo_headers,
        json={
            "reason_category": "customer_returned",
            "notes": "Customer returned 1 pack",
            "items": [
                {
                    "sale_item_id": credit_sale["items"][0]["id"],
                    "product_id": tea_prod["id"],
                    "quantity": "1.000",
                }
            ],
        },
    )
    assert ret_res.status_code == 201, ret_res.text
    ret_body = ret_res.json()
    assert ret_body["restocked"] is True
    assert Decimal(ret_body["credit_note"]["total_amount"]) > Decimal("0")
    assert Decimal(ret_body["credit_note"]["cgst_total"]) > Decimal("0")

    # Verify Damaged return on SUGAR_1KG does NOT restock sellable stock
    dmg_ret_res = await client.post(
        f"/api/v1/sales/{upi_sale['id']}/return",
        headers=demo_headers,
        json={
            "reason_category": "damaged",
            "notes": "Torn bag",
            "items": [
                {
                    "sale_item_id": upi_sale["items"][0]["id"],
                    "product_id": sugar_prod["id"],
                    "quantity": "1.000",
                }
            ],
        },
    )
    assert dmg_ret_res.status_code == 201, dmg_ret_res.text
    assert dmg_ret_res.json()["restocked"] is False

    # 5e. Quick Damaged Stock Write-Off on OIL_1L -> deducts stock & logs Expense
    wo_res = await client.post(
        "/api/v1/inventory/write-off",
        headers=demo_headers,
        json={
            "product_id": oil_prod["id"],
            "quantity": "1.000",
            "reason": "damaged",
            "notes": "Leaked 1 L pouch on shelf",
        },
    )
    assert wo_res.status_code == 201, wo_res.text
    wo_body = wo_res.json()
    assert Decimal(wo_body["loss_amount"]) > Decimal("0")
    assert wo_body["expense_id"] is not None

    prods_after = (
        await client.get("/api/v1/inventory/products", headers=demo_headers)
    ).json()
    assert (
        Decimal(next(p for p in prods_after if p["sku"] == "TEA_250G")["current_stock"])
        == tea_before_ret + Decimal("1.000")
    )
    assert (
        Decimal(next(p for p in prods_after if p["sku"] == "SUGAR_1KG")["current_stock"])
        == sugar_before_ret
    )
    assert (
        Decimal(next(p for p in prods_after if p["sku"] == "OIL_1L")["current_stock"])
        == oil_before_wo - Decimal("1.000")
    )

    expenses_after = (
        await client.get("/api/v1/expenses", headers=demo_headers)
    ).json()
    assert any("Inventory Loss (Damaged)" in e["vendor_name"] for e in expenses_after)

    summary_final = (
        await client.get("/api/v1/finance/reports/summary", headers=demo_headers)
    ).json()
    assert summary_final["trial_balance_check"]["is_balanced"] is True

    # 6. AI chat returns structured non-empty reply & normalized message/summary keys
    ai_res = await client.post(
        "/api/v1/ai/chat",
        headers=demo_headers,
        json={"message": "Check low-stock items"},
    )
    assert ai_res.status_code == 200, ai_res.text
    ai_body = ai_res.json()
    assert len(ai_body["reply"].strip()) > 0
    assert ai_body["message"] == ai_body["reply"]
    assert ai_body["summary"] == ai_body["reply"]
    assert "inventory_agent" in ai_body["agents_used"]

    wf_res = await client.post(
        "/api/v1/ai/workflows/low-stock-purchasing",
        headers=demo_headers,
    )
    assert wf_res.status_code == 200, wf_res.text
    wf_body = wf_res.json()
    assert len(wf_body["reply"].strip()) > 0
    assert wf_body["message"] == wf_body["reply"]
    assert len(wf_body["approvals_created"]) >= 1
    assert "approvals" in wf_body["reply"].lower()

    # 6b. Batch & Expiry tracking + Expiring Soon filter + AI clearance awareness
    all_prods = (
        await client.get("/api/v1/inventory/products", headers=demo_headers)
    ).json()
    oil_seeded = next(p for p in all_prods if p["sku"] == "OIL_1L")
    atta_seeded = next(p for p in all_prods if p["sku"] == "ATTA_5KG")
    tea_seeded = next(p for p in all_prods if p["sku"] == "TEA_250G")
    assert oil_seeded["batch_number"] == "OIL-B2612"
    assert oil_seeded["expiry_date"] is not None
    assert oil_seeded["is_expiring_soon"] is True
    assert 0 <= oil_seeded["days_to_expiry"] <= 15
    assert atta_seeded["batch_number"] == "ATT-W9201"
    assert atta_seeded["is_expiring_soon"] is True
    assert tea_seeded["batch_number"] == "TEA-K104"
    assert tea_seeded["is_expiring_soon"] is False

    exp_res = await client.get(
        "/api/v1/inventory/products?expiring_soon=true", headers=demo_headers
    )
    assert exp_res.status_code == 200, exp_res.text
    exp_skus = {p["sku"] for p in exp_res.json()}
    assert "OIL_1L" in exp_skus
    assert "ATTA_5KG" in exp_skus
    assert "TEA_250G" not in exp_skus

    clearance_ai = await client.post(
        "/api/v1/ai/chat",
        headers=demo_headers,
        json={"message": "What should I discount or clear today?"},
    )
    assert clearance_ai.status_code == 200, clearance_ai.text
    clearance_body = clearance_ai.json()
    assert "inventory_agent" in clearance_body["agents_used"]
    assert "OIL_1L" in clearance_body["reply"] or "Mustard Oil" in clearance_body["reply"]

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
