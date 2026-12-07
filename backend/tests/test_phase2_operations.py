from decimal import Decimal

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.inventory import MovementType, StockBalance, StockMovement
from app.models.sales import Refund, Sale, SaleItem


async def _setup_tenant(
    client: httpx.AsyncClient, email: str, biz_name: str
) -> tuple[dict, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "name": biz_name + " Owner",
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["tokens"]["access_token"]

    biz = await client.post(
        "/api/v1/businesses",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": biz_name, "default_branch_name": "Main Branch"},
    )
    assert biz.status_code == 201, biz.text
    biz_id = biz.json()["id"]
    headers = {"Authorization": f"Bearer {token}", "X-Business-ID": biz_id}
    return headers, biz_id


@pytest.mark.asyncio
async def test_default_units_and_sale_refund_lifecycle(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    headers, _ = await _setup_tenant(client, "kirana@example.com", "Kirana Mart")

    # 1. Verify default units (pcs, kg, g, l, pack)
    units_res = await client.get("/api/v1/units", headers=headers)
    assert units_res.status_code == 200
    symbols = {u["symbol"] for u in units_res.json()}
    assert {"pcs", "kg", "g", "l", "pack"}.issubset(symbols)
    kg_unit = next(u for u in units_res.json() if u["symbol"] == "kg")

    # 2. Create category + product with opening stock 10.000 kg
    cat_res = await client.post(
        "/api/v1/categories",
        headers=headers,
        json={"name": "Staples", "description": "Rice and grains"},
    )
    assert cat_res.status_code == 201
    cat_id = cat_res.json()["id"]

    prod_res = await client.post(
        "/api/v1/inventory/products",
        headers=headers,
        json={
            "category_id": cat_id,
            "unit_id": kg_unit["id"],
            "sku": "RICE-BAS-01",
            "barcode": "8901234567890",
            "name": "Basmati Rice",
            "cost_price": "80.00",
            "selling_price": "120.00",
            "tax_rate": "5.00",
            "reorder_level": "3.000",
            "opening_stock": "10.000",
        },
    )
    assert prod_res.status_code == 201, prod_res.text
    product = prod_res.json()
    assert Decimal(product["current_stock"]) == Decimal("10.000")
    assert product["is_low_stock"] is False

    # 3. Create customer
    cust_res = await client.post(
        "/api/v1/customers",
        headers=headers,
        json={"name": "Rohan Verma", "phone": "+919876500001"},
    )
    assert cust_res.status_code == 201
    customer_id = cust_res.json()["id"]

    # 4. Record a sale for 8.000 kg (drops stock to 2.000 <= reorder_level 3.000)
    sale_res = await client.post(
        "/api/v1/sales",
        headers=headers,
        json={
            "customer_id": customer_id,
            "payment_method": "upi",
            "discount_amount": "10.00",
            "items": [
                {
                    "product_id": product["id"],
                    "quantity": "8.000",
                    "discount_amount": "0.00",
                }
            ],
        },
    )
    assert sale_res.status_code == 201, sale_res.text
    sale = sale_res.json()
    # 8 * 120.00 = 960.00; tax 5% of 960 = 48.00; order discount 10.00 => 998.00
    assert Decimal(sale["subtotal"]) == Decimal("960.00")
    assert Decimal(sale["tax_amount"]) == Decimal("48.00")
    assert Decimal(sale["discount_amount"]) == Decimal("10.00")
    assert Decimal(sale["total_amount"]) == Decimal("998.00")
    assert sale["status"] == "completed"

    # Check DB records: stock_balances == 2.000, stock_movements has sale_out -8.000
    bal = (
        await db_session.execute(
            select(StockBalance).where(StockBalance.product_id == product["id"])
        )
    ).scalar_one()
    assert bal.quantity == Decimal("2.000")

    sale_out_moves = (
        await db_session.execute(
            select(StockMovement).where(
                StockMovement.product_id == product["id"],
                StockMovement.movement_type == MovementType.SALE_OUT,
            )
        )
    ).scalars().all()
    assert len(sale_out_moves) == 1
    assert sale_out_moves[0].quantity_delta == Decimal("-8.000")

    # Verify low-stock filter now returns the product
    low_res = await client.get(
        "/api/v1/inventory/products?low_stock=true", headers=headers
    )
    assert low_res.status_code == 200
    assert len(low_res.json()) == 1
    assert low_res.json()[0]["is_low_stock"] is True

    # 5. Customer detail reflects purchase summary
    cust_detail = await client.get(
        f"/api/v1/customers/{customer_id}", headers=headers
    )
    assert cust_detail.status_code == 200
    assert cust_detail.json()["purchase_summary"]["completed_orders"] == 1
    assert Decimal(cust_detail.json()["purchase_summary"]["total_spent"]) == Decimal("998.00")

    # 6. Refund the sale -> restores stock to 10.000 via return_in
    refund_res = await client.post(
        f"/api/v1/sales/{sale['id']}/refund",
        headers=headers,
        json={"reason": "Customer returned unopened bag"},
    )
    assert refund_res.status_code == 200, refund_res.text
    assert refund_res.json()["status"] == "refunded"
    assert len(refund_res.json()["refunds"]) == 1

    await db_session.refresh(bal)
    assert bal.quantity == Decimal("10.000")

    return_moves = (
        await db_session.execute(
            select(StockMovement).where(
                StockMovement.product_id == product["id"],
                StockMovement.movement_type == MovementType.RETURN_IN,
            )
        )
    ).scalars().all()
    assert len(return_moves) == 1
    assert return_moves[0].quantity_delta == Decimal("8.000")

    refunds = (await db_session.execute(select(Refund))).scalars().all()
    assert len(refunds) == 1

    audit_actions = {
        row.action
        for row in (await db_session.execute(select(AuditLog))).scalars().all()
    }
    assert {"sale.created", "sale.refunded"}.issubset(audit_actions)

    # Second refund attempt should fail with 409 Conflict
    dup_refund = await client.post(
        f"/api/v1/sales/{sale['id']}/refund",
        headers=headers,
        json={"reason": "Duplicate refund attempt"},
    )
    assert dup_refund.status_code == 409


@pytest.mark.asyncio
async def test_overselling_returns_422_without_partial_writes(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    headers, _ = await _setup_tenant(client, "oversell@example.com", "Oversell Shop")

    prod_res = await client.post(
        "/api/v1/inventory/products",
        headers=headers,
        json={
            "sku": "MILK-1L",
            "name": "Fresh Milk 1L",
            "selling_price": "60.00",
            "opening_stock": "3.000",
        },
    )
    assert prod_res.status_code == 201
    product_id = prod_res.json()["id"]

    # Attempt to sell 5.000 when only 3.000 is in stock
    bad_sale = await client.post(
        "/api/v1/sales",
        headers=headers,
        json={
            "payment_method": "cash",
            "items": [{"product_id": product_id, "quantity": "5.000"}],
        },
    )
    assert bad_sale.status_code == 422
    assert bad_sale.json()["error"]["code"] == "insufficient_stock"

    # Verify zero sales/sale_items written and stock remains 3.000
    assert (await db_session.execute(select(Sale))).scalars().all() == []
    assert (await db_session.execute(select(SaleItem))).scalars().all() == []
    bal = (
        await db_session.execute(
            select(StockBalance).where(StockBalance.product_id == product_id)
        )
    ).scalar_one()
    assert bal.quantity == Decimal("3.000")


@pytest.mark.asyncio
async def test_phase2_cross_tenant_isolation(
    client: httpx.AsyncClient,
) -> None:
    headers_a, _ = await _setup_tenant(client, "tenanta@example.com", "Tenant A Store")
    headers_b, biz_b_id = await _setup_tenant(client, "tenantb@example.com", "Tenant B Store")

    # Tenant B creates product, customer, supplier, and sale
    prod_b = (
        await client.post(
            "/api/v1/inventory/products",
            headers=headers_b,
            json={
                "sku": "B-SKU-1",
                "name": "Tenant B Secret Product",
                "selling_price": "100.00",
                "opening_stock": "5.000",
            },
        )
    ).json()

    cust_b = (
        await client.post(
            "/api/v1/customers",
            headers=headers_b,
            json={"name": "Tenant B Customer"},
        )
    ).json()

    sup_b = (
        await client.post(
            "/api/v1/suppliers",
            headers=headers_b,
            json={"name": "Tenant B Supplier"},
        )
    ).json()

    sale_b = (
        await client.post(
            "/api/v1/sales",
            headers=headers_b,
            json={
                "customer_id": cust_b["id"],
                "payment_method": "cash",
                "items": [{"product_id": prod_b["id"], "quantity": "1.000"}],
            },
        )
    ).json()

    # Tenant A listing returns empty
    assert (await client.get("/api/v1/inventory/products", headers=headers_a)).json() == []
    assert (await client.get("/api/v1/customers", headers=headers_a)).json() == []
    assert (await client.get("/api/v1/suppliers", headers=headers_a)).json() == []
    assert (await client.get("/api/v1/sales", headers=headers_a)).json() == []

    # Tenant A trying to access/mutate Tenant B resources gets 404 (or 403 if using Tenant B header)
    assert (
        await client.patch(
            f"/api/v1/inventory/products/{prod_b['id']}",
            headers=headers_a,
            json={"name": "Hacked"},
        )
    ).status_code == 404

    assert (
        await client.post(
            "/api/v1/inventory/movements",
            headers=headers_a,
            json={
                "product_id": prod_b["id"],
                "movement_type": "adjustment",
                "quantity_delta": "5.000",
                "notes": "Cross-tenant tamper attempt",
            },
        )
    ).status_code == 404

    assert (
        await client.post(
            "/api/v1/sales",
            headers=headers_a,
            json={
                "payment_method": "cash",
                "items": [{"product_id": prod_b["id"], "quantity": "1.000"}],
            },
        )
    ).status_code == 404

    assert (
        await client.get(
            f"/api/v1/customers/{cust_b['id']}", headers=headers_a
        )
    ).status_code == 404

    assert (
        await client.patch(
            f"/api/v1/suppliers/{sup_b['id']}",
            headers=headers_a,
            json={"name": "Hacked Supplier"},
        )
    ).status_code == 404

    assert (
        await client.get(f"/api/v1/sales/{sale_b['id']}", headers=headers_a)
    ).status_code == 404

    assert (
        await client.post(
            f"/api/v1/sales/{sale_b['id']}/refund",
            headers=headers_a,
            json={"reason": "Unauthorized refund"},
        )
    ).status_code == 404

    # Tenant A passing Tenant B's X-Business-ID header directly gets 403 Forbidden
    assert (
        await client.get(
            "/api/v1/inventory/products",
            headers={**headers_a, "X-Business-ID": biz_b_id},
        )
    ).status_code == 403
