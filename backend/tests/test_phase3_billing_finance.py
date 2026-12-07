from decimal import Decimal

import httpx
import pytest


async def _setup_gst_tenant(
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
            "address": "CG Road, Ahmedabad",
            "default_branch_name": "Main Branch",
        },
    )
    assert biz.status_code == 201, biz.text
    biz_id = biz.json()["id"]
    return {"Authorization": f"Bearer {token}", "X-Business-ID": biz_id}, biz_id


@pytest.mark.asyncio
async def test_chart_of_accounts_seeded_and_gst_intra_vs_inter_state(
    client: httpx.AsyncClient,
) -> None:
    headers, _ = await _setup_gst_tenant(
        client, "gstbiz@example.com", "Gujarat Traders", "24AAACP1234A1Z5"
    )

    # 1. Verify default Indian Chart of Accounts seeded
    acc_res = await client.get("/api/v1/finance/accounts", headers=headers)
    assert acc_res.status_code == 200
    codes = {a["code"] for a in acc_res.json()}
    assert {
        "1001",
        "1002",
        "1100",
        "1200",
        "2001",
        "2101",
        "2102",
        "2103",
        "3001",
        "4001",
        "5001",
        "5002",
    }.issubset(codes)

    # 2. Intra-state invoice (state 24 == 24) -> CGST + SGST split 50/50, IGST = 0
    intra_res = await client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "place_of_supply_state": "24",
            "pricing_mode": "tax_exclusive",
            "items": [
                {
                    "description": "Consulting Service",
                    "hsn_sac": "998311",
                    "quantity": "1.000",
                    "unit_price": "1000.00",
                    "tax_rate": "18.00",
                }
            ],
        },
    )
    assert intra_res.status_code == 201, intra_res.text
    intra = intra_res.json()
    assert Decimal(intra["cgst_total"]) == Decimal("90.00")
    assert Decimal(intra["sgst_total"]) == Decimal("90.00")
    assert Decimal(intra["igst_total"]) == Decimal("0.00")
    assert Decimal(intra["grand_total"]) == Decimal("1180.00")

    # 3. Inter-state invoice (state 27 != 24) -> 100% IGST, CGST/SGST = 0
    inter_res = await client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "place_of_supply_state": "27",
            "pricing_mode": "tax_exclusive",
            "items": [
                {
                    "description": "Bulk Sugar 50kg",
                    "hsn_sac": "1701",
                    "quantity": "1.000",
                    "unit_price": "1000.00",
                    "tax_rate": "18.00",
                }
            ],
        },
    )
    assert inter_res.status_code == 201, inter_res.text
    inter = inter_res.json()
    assert Decimal(inter["cgst_total"]) == Decimal("0.00")
    assert Decimal(inter["sgst_total"]) == Decimal("0.00")
    assert Decimal(inter["igst_total"]) == Decimal("180.00")
    assert Decimal(inter["grand_total"]) == Decimal("1180.00")

    # 4. Tax-inclusive invoice (1180.00 @ 18% -> taxable 1000.00, tax 180.00)
    incl_res = await client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "place_of_supply_state": "24",
            "pricing_mode": "tax_inclusive",
            "items": [
                {
                    "description": "Retail Pack",
                    "quantity": "1.000",
                    "unit_price": "1180.00",
                    "tax_rate": "18.00",
                }
            ],
        },
    )
    assert incl_res.status_code == 201, incl_res.text
    incl = incl_res.json()
    assert Decimal(incl["cgst_total"]) == Decimal("90.00")
    assert Decimal(incl["sgst_total"]) == Decimal("90.00")
    assert Decimal(incl["grand_total"]) == Decimal("1180.00")


@pytest.mark.asyncio
async def test_invoice_finalize_ledger_payments_pdf_credit_note_and_expenses(
    client: httpx.AsyncClient,
) -> None:
    headers, _ = await _setup_gst_tenant(
        client, "ledger@example.com", "Ledger Stores", "24AAACP1234A1Z5"
    )

    cust = (
        await client.post(
            "/api/v1/customers",
            headers=headers,
            json={"name": "Meera Enterprises", "gstin": "24AAACB9999B1Z2"},
        )
    ).json()

    # Create draft invoice
    draft = (
        await client.post(
            "/api/v1/invoices",
            headers=headers,
            json={
                "customer_id": cust["id"],
                "place_of_supply_state": "24",
                "items": [
                    {
                        "description": "Premium Tea 1kg",
                        "hsn_sac": "0902",
                        "quantity": "2.000",
                        "unit_price": "500.00",
                        "tax_rate": "18.00",
                    }
                ],
            },
        )
    ).json()
    assert draft["status"] == "draft"
    assert draft["invoice_number"] is None

    # Finalize invoice -> assigns sequential number & posts balanced journal entry
    fin_res = await client.post(
        f"/api/v1/invoices/{draft['id']}/finalize", headers=headers
    )
    assert fin_res.status_code == 200, fin_res.text
    fin = fin_res.json()
    assert fin["status"] == "issued"
    assert fin["invoice_number"].startswith("INV-")
    assert Decimal(fin["balance_due"]) == Decimal("1180.00")

    # Editing a finalized invoice must be rejected (409 Conflict)
    edit_res = await client.patch(
        f"/api/v1/invoices/{draft['id']}",
        headers=headers,
        json={"notes": "Tamper after finalize"},
    )
    assert edit_res.status_code == 409

    # PDF generation works
    pdf_res = await client.get(
        f"/api/v1/invoices/{draft['id']}/pdf", headers=headers
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    # Partial payment 500.00 -> status partially_paid, balance_due 680.00
    p1 = await client.post(
        "/api/v1/payments",
        headers=headers,
        json={
            "invoice_id": draft["id"],
            "amount": "500.00",
            "method": "upi",
            "reference_number": "UPI-101",
        },
    )
    assert p1.status_code == 201, p1.text

    inv_after_p1 = (
        await client.get(f"/api/v1/invoices/{draft['id']}", headers=headers)
    ).json()
    assert inv_after_p1["status"] == "partially_paid"
    assert Decimal(inv_after_p1["amount_paid"]) == Decimal("500.00")
    assert Decimal(inv_after_p1["balance_due"]) == Decimal("680.00")

    # Remaining payment 680.00 -> status paid, balance_due 0.00
    p2 = await client.post(
        "/api/v1/payments",
        headers=headers,
        json={"invoice_id": draft["id"], "amount": "680.00", "method": "cash"},
    )
    assert p2.status_code == 201

    inv_after_p2 = (
        await client.get(f"/api/v1/invoices/{draft['id']}", headers=headers)
    ).json()
    assert inv_after_p2["status"] == "paid"
    assert Decimal(inv_after_p2["balance_due"]) == Decimal("0.00")

    # Record an expense
    exp_res = await client.post(
        "/api/v1/expenses",
        headers=headers,
        json={
            "vendor_name": "Torrent Power",
            "amount": "200.00",
            "payment_method": "bank_transfer",
            "notes": "Electricity bill",
        },
    )
    assert exp_res.status_code == 201, exp_res.text
    assert exp_res.json()["journal_entry_id"] is not None

    # Create & finalize second invoice, then issue partial credit note
    inv2 = (
        await client.post(
            "/api/v1/invoices",
            headers=headers,
            json={
                "place_of_supply_state": "27",
                "items": [
                    {
                        "description": "Goods",
                        "quantity": "1.000",
                        "unit_price": "1000.00",
                        "tax_rate": "18.00",
                    }
                ],
            },
        )
    ).json()
    await client.post(f"/api/v1/invoices/{inv2['id']}/finalize", headers=headers)
    cn_res = await client.post(
        f"/api/v1/invoices/{inv2['id']}/credit-notes",
        headers=headers,
        json={"reason": "Damaged unit discount", "amount": "118.00"},
    )
    assert cn_res.status_code == 201, cn_res.text

    # Verify all journal entries are balanced (debits == credits)
    je_res = await client.get("/api/v1/finance/journal-entries", headers=headers)
    assert je_res.status_code == 200
    entries = je_res.json()
    assert len(entries) >= 5
    for je in entries:
        assert Decimal(je["total_debit"]) == Decimal(je["total_credit"])
        assert Decimal(je["total_debit"]) > Decimal("0.00")

    # Verify financial report summary
    rep_res = await client.get("/api/v1/finance/reports/summary", headers=headers)
    assert rep_res.status_code == 200, rep_res.text
    rep = rep_res.json()
    assert rep["trial_balance_check"]["is_balanced"] is True
    assert Decimal(rep["profit_and_loss"]["revenue"]) == Decimal("1900.00")
    assert Decimal(rep["profit_and_loss"]["operating_expenses"]) == Decimal("200.00")
    assert Decimal(rep["profit_and_loss"]["net_profit"]) == Decimal("1700.00")
    assert Decimal(rep["receivables"]["total_outstanding"]) == Decimal("1062.00")


@pytest.mark.asyncio
async def test_phase3_cross_tenant_isolation(client: httpx.AsyncClient) -> None:
    headers_a, _ = await _setup_gst_tenant(
        client, "p3a@example.com", "Tenant A Billing", "24AAACP1234A1Z5"
    )
    headers_b, biz_b_id = await _setup_gst_tenant(
        client, "p3b@example.com", "Tenant B Billing", "27AAACP1234A1Z5"
    )

    # Tenant B creates & finalizes invoice and records expense
    inv_b = (
        await client.post(
            "/api/v1/invoices",
            headers=headers_b,
            json={
                "place_of_supply_state": "27",
                "items": [
                    {
                        "description": "Secret Item",
                        "quantity": "1.000",
                        "unit_price": "500.00",
                        "tax_rate": "5.00",
                    }
                ],
            },
        )
    ).json()
    await client.post(f"/api/v1/invoices/{inv_b['id']}/finalize", headers=headers_b)

    await client.post(
        "/api/v1/expenses",
        headers=headers_b,
        json={"vendor_name": "Secret Vendor", "amount": "150.00"},
    )

    # Tenant A listing sees none of Tenant B's records
    assert (await client.get("/api/v1/invoices", headers=headers_a)).json() == []
    assert (await client.get("/api/v1/expenses", headers=headers_a)).json() == []

    # Tenant A attempting to access/mutate Tenant B invoice returns 404
    assert (
        await client.get(f"/api/v1/invoices/{inv_b['id']}", headers=headers_a)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/invoices/{inv_b['id']}/pdf", headers=headers_a)
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/invoices/{inv_b['id']}/finalize", headers=headers_a
        )
    ).status_code == 404
    assert (
        await client.post(
            "/api/v1/payments",
            headers=headers_a,
            json={"invoice_id": inv_b["id"], "amount": "100.00", "method": "cash"},
        )
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/invoices/{inv_b['id']}/credit-notes",
            headers=headers_a,
            json={"reason": "Unauthorized"},
        )
    ).status_code == 404

    # Tenant A spoofing X-Business-ID of Tenant B gets 403
    assert (
        await client.get(
            "/api/v1/finance/reports/summary",
            headers={**headers_a, "X-Business-ID": biz_b_id},
        )
    ).status_code == 403
