from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.security import hash_password
from app.core.tenant_context import TenantContext
from app.models.agents import ApprovalActionType
from app.models.billing import InvoicePaymentMethod, PricingMode
from app.models.membership import MembershipRole
from app.models.sales import PaymentMethod
from app.repositories.business_repo import BusinessRepository
from app.repositories.inventory_repo import InventoryRepository
from app.repositories.sales_repo import SalesRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import AuthResponse, UserResponse
from app.schemas.billing import InvoiceCreate, InvoiceItemCreate, PaymentCreate
from app.schemas.business import BusinessCreateRequest
from app.schemas.catalog import CategoryCreate, ProductCreate
from app.schemas.finance import ExpenseCreate
from app.schemas.parties import CustomerCreate, SupplierCreate
from app.schemas.procurement import SupplierProductCreate
from app.schemas.sales import SaleCreate, SaleItemCreate
from app.services.approval_service import ApprovalService
from app.services.auth_service import AuthService
from app.services.billing_service import BillingService
from app.services.business_service import BusinessService
from app.services.catalog_service import CatalogService
from app.services.finance_service import FinanceService
from app.services.parties_service import PartiesService
from app.services.procurement_service import ProcurementService
from app.services.sales_service import SalesService

DEMO_EMAIL = "demo@easybiz.in"
DEMO_PASSWORD = "EasyBizDemo123!"
DEMO_OWNER_NAME = "Rajesh Sharma (Demo)"
DEMO_BUSINESS_NAME = "Sharma Kirana & General Store"
DEMO_GSTIN = "19AABCS1429B1Z5"
DEMO_ADDRESS = "College Street, Kolkata, West Bengal (19)"


async def ensure_demo_store(
    db: AsyncSession,
    *,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    """Idempotently ensure the isolated demo user & sample store exist, returning auth tokens."""
    users = UserRepository(db)
    user = await users.get_by_email(DEMO_EMAIL)
    if user is None:
        user = await users.create(
            name=DEMO_OWNER_NAME,
            email=DEMO_EMAIL,
            phone="+919830144210",
            password_hash=hash_password(DEMO_PASSWORD),
        )
        await db.commit()
        await db.refresh(user)

    biz_repo = BusinessRepository(db)
    existing_businesses = await biz_repo.list_for_user(user.id)
    if not existing_businesses:
        await _populate_demo_business(
            db,
            user_id=user.id,
            request_id=request_id,
            ip_address=ip_address,
        )

    return AuthResponse(
        user=UserResponse.model_validate(user),
        tokens=AuthService._issue_tokens(user.id),
        is_demo=True,
    )


async def _populate_demo_business(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    biz_service = BusinessService(db)
    biz = await biz_service.create_business(
        user_id,
        BusinessCreateRequest(
            name=DEMO_BUSINESS_NAME,
            business_type="retail_grocery",
            gstin=DEMO_GSTIN,
            address=DEMO_ADDRESS,
            default_branch_name="Main Counter",
            branch_address="14B College Street, Kolkata 700073",
        ),
        request_id=request_id,
        ip_address=ip_address,
    )

    tenant = TenantContext(
        user_id=user_id,
        business_id=biz.id,
        role=MembershipRole.OWNER,
    )

    catalog = CatalogService(db)
    units = await catalog.list_units(tenant)
    unit_by_sym = {u.symbol: u.id for u in units}
    pcs_id = unit_by_sym.get("pcs") or units[0].id
    kg_id = unit_by_sym.get("kg") or pcs_id
    litre_id = unit_by_sym.get("l") or pcs_id
    pack_id = unit_by_sym.get("pack") or pcs_id

    cat_staples = await catalog.create_category(
        tenant, CategoryCreate(name="Staples", description="Atta, rice & sugar")
    )
    cat_pulses = await catalog.create_category(
        tenant, CategoryCreate(name="Pulses", description="Dal & lentils")
    )
    cat_oils = await catalog.create_category(
        tenant, CategoryCreate(name="Oils", description="Cooking oils & ghee")
    )
    cat_bev = await catalog.create_category(
        tenant, CategoryCreate(name="Beverages", description="Tea & coffee")
    )
    cat_care = await catalog.create_category(
        tenant, CategoryCreate(name="Personal Care", description="Soaps & hygiene")
    )

    p_atta = await catalog.create_product(
        tenant,
        ProductCreate(
            category_id=cat_staples.id,
            unit_id=kg_id,
            sku="ATTA_5KG",
            barcode="8901725121112",
            name="Aashirvaad Atta - 5 kg",
            cost_price=Decimal("218.00"),
            selling_price=Decimal("260.00"),
            tax_rate=Decimal("5.00"),
            reorder_level=Decimal("10.000"),
            opening_stock=Decimal("8.000"),
        ),
    )
    p_toor = await catalog.create_product(
        tenant,
        ProductCreate(
            category_id=cat_pulses.id,
            unit_id=kg_id,
            sku="TOOR_1KG",
            barcode="8901725122225",
            name="Toor Dal Premium - 1 kg",
            cost_price=Decimal("138.00"),
            selling_price=Decimal("165.00"),
            tax_rate=Decimal("5.00"),
            reorder_level=Decimal("12.000"),
            opening_stock=Decimal("9.000"),
        ),
    )
    p_oil = await catalog.create_product(
        tenant,
        ProductCreate(
            category_id=cat_oils.id,
            unit_id=litre_id,
            sku="OIL_1L",
            barcode="8901725123338",
            name="Fortune Sunflower Oil - 1 L",
            cost_price=Decimal("124.00"),
            selling_price=Decimal("145.00"),
            tax_rate=Decimal("5.00"),
            reorder_level=Decimal("10.000"),
            opening_stock=Decimal("22.000"),
        ),
    )
    p_tea = await catalog.create_product(
        tenant,
        ProductCreate(
            category_id=cat_bev.id,
            unit_id=pack_id,
            sku="TEA_250G",
            barcode="8901725124441",
            name="Tata Tea Gold - 250 g",
            cost_price=Decimal("108.00"),
            selling_price=Decimal("130.00"),
            tax_rate=Decimal("5.00"),
            reorder_level=Decimal("8.000"),
            opening_stock=Decimal("26.000"),
        ),
    )
    p_sugar = await catalog.create_product(
        tenant,
        ProductCreate(
            category_id=cat_staples.id,
            unit_id=kg_id,
            sku="SUGAR_1KG",
            barcode="8901725125554",
            name="Refined Sulphur-Free Sugar - 1 kg",
            cost_price=Decimal("41.00"),
            selling_price=Decimal("48.00"),
            tax_rate=Decimal("5.00"),
            reorder_level=Decimal("15.000"),
            opening_stock=Decimal("35.000"),
        ),
    )
    p_soap = await catalog.create_product(
        tenant,
        ProductCreate(
            category_id=cat_care.id,
            unit_id=pack_id,
            sku="SOAP_PACK",
            barcode="8901725126667",
            name="Dettol Original Soap (Pack of 4)",
            cost_price=Decimal("112.00"),
            selling_price=Decimal("140.00"),
            tax_rate=Decimal("18.00"),
            reorder_level=Decimal("8.000"),
            opening_stock=Decimal("16.000"),
        ),
    )

    parties = PartiesService(db)
    cust_sharma = await parties.create_customer(
        tenant,
        CustomerCreate(
            name="Sharma General Stores",
            phone="+919830144210",
            email="orders@sharmastores.in",
            address="MG Road, Kolkata, West Bengal",
        ),
    )
    cust_anita = await parties.create_customer(
        tenant,
        CustomerCreate(
            name="Anita Das",
            phone="+919874211904",
            address="Salt Lake Sector II, Kolkata",
        ),
    )
    cust_subrata = await parties.create_customer(
        tenant,
        CustomerCreate(
            name="Subrata Roy",
            phone="+919007588321",
            address="Ballygunge, Kolkata",
        ),
    )

    sup_gopal = await parties.create_supplier(
        tenant,
        SupplierCreate(
            name="Gopal Traders",
            contact_person="Gopal Agarwal",
            phone="+919831011223",
            email="sales@gopaltraders.in",
            gstin="19AAACG5432K1Z2",
            address="Burrabazar Wholesale Market, Kolkata",
        ),
    )
    sup_bengal = await parties.create_supplier(
        tenant,
        SupplierCreate(
            name="Bengal Agro Distributors",
            contact_person="Suman Chatterjee",
            phone="+919830599881",
            email="dispatch@bengalagro.in",
            gstin="19AAACB9876M1Z8",
            address="Howrah Maidan Industrial Hub",
        ),
    )

    procurement = ProcurementService(db)
    for sup_id, prod_id, s_sku, cost, lead, pref in (
        (sup_gopal.id, p_atta.id, "GT-ATTA-5", Decimal("218.00"), 1, True),
        (sup_gopal.id, p_toor.id, "GT-TOOR-1", Decimal("138.00"), 1, True),
        (sup_gopal.id, p_sugar.id, "GT-SUG-1", Decimal("41.00"), 2, True),
        (sup_bengal.id, p_oil.id, "BA-OIL-1L", Decimal("124.00"), 2, True),
        (sup_bengal.id, p_tea.id, "BA-TEA-250", Decimal("108.00"), 2, True),
        (sup_bengal.id, p_soap.id, "BA-SOAP-4", Decimal("112.00"), 3, True),
    ):
        await procurement.upsert_supplier_product(
            tenant,
            sup_id,
            SupplierProductCreate(
                product_id=prod_id,
                supplier_sku=s_sku,
                unit_cost=cost,
                lead_time_days=lead,
                is_preferred=pref,
            ),
        )

    # Past 4 days of POS sales (deducting ATTA_5KG by 3 -> 5 left, TOOR_1KG by 3 -> 6 left)
    sales_svc = SalesService(db)
    sales_repo = SalesRepository(db)
    now = datetime.now(timezone.utc)
    demo_sales_plan = [
        (
            3,
            cust_subrata.id,
            PaymentMethod.UPI,
            [
                SaleItemCreate(product_id=p_oil.id, quantity=Decimal("2.000")),
                SaleItemCreate(product_id=p_sugar.id, quantity=Decimal("3.000")),
            ],
        ),
        (
            2,
            cust_anita.id,
            PaymentMethod.CASH,
            [
                SaleItemCreate(product_id=p_atta.id, quantity=Decimal("2.000")),
                SaleItemCreate(product_id=p_tea.id, quantity=Decimal("2.000")),
            ],
        ),
        (
            1,
            cust_sharma.id,
            PaymentMethod.CARD,
            [
                SaleItemCreate(product_id=p_toor.id, quantity=Decimal("2.000")),
                SaleItemCreate(product_id=p_soap.id, quantity=Decimal("2.000")),
            ],
        ),
        (
            0,
            cust_subrata.id,
            PaymentMethod.UPI,
            [
                SaleItemCreate(product_id=p_atta.id, quantity=Decimal("1.000")),
                SaleItemCreate(product_id=p_toor.id, quantity=Decimal("1.000")),
                SaleItemCreate(product_id=p_oil.id, quantity=Decimal("2.000")),
                SaleItemCreate(product_id=p_tea.id, quantity=Decimal("2.000")),
                SaleItemCreate(product_id=p_sugar.id, quantity=Decimal("2.000")),
            ],
        ),
    ]
    for days_ago, cust_id, method, items in demo_sales_plan:
        created_sale = await sales_svc.create_sale(
            tenant,
            SaleCreate(customer_id=cust_id, payment_method=method, items=items),
        )
        if days_ago > 0:
            sale_row = await sales_repo.get_sale(tenant, created_sale.id)
            if sale_row is not None:
                sale_row.created_at = now - timedelta(days=days_ago)
                await db.commit()

    # Finalized GST invoices (intra-state 19 -> CGST + SGST) + partial payment + expenses
    billing = BillingService(db)
    inv1 = await billing.create_invoice(
        tenant,
        InvoiceCreate(
            customer_id=cust_sharma.id,
            place_of_supply_state="19",
            pricing_mode=PricingMode.TAX_EXCLUSIVE,
            notes="Monthly kirana wholesale supply",
            items=[
                InvoiceItemCreate(
                    product_id=p_atta.id,
                    description="Aashirvaad Atta - 5 kg (Wholesale Lot)",
                    hsn_sac="1101",
                    quantity=Decimal("10.000"),
                    unit_price=Decimal("260.00"),
                    tax_rate=Decimal("5.00"),
                ),
                InvoiceItemCreate(
                    product_id=p_oil.id,
                    description="Fortune Sunflower Oil - 1 L",
                    hsn_sac="1512",
                    quantity=Decimal("10.000"),
                    unit_price=Decimal("145.00"),
                    tax_rate=Decimal("5.00"),
                ),
            ],
        ),
    )
    finalized_inv1 = await billing.finalize_invoice(tenant, inv1.id)
    await billing.record_payment(
        tenant,
        PaymentCreate(
            invoice_id=finalized_inv1.id,
            amount=Decimal("1052.50"),
            method=InvoicePaymentMethod.UPI,
            reference_number="UPI-DEMO-4401",
            notes="Part payment via BharatPe UPI",
        ),
    )

    inv2 = await billing.create_invoice(
        tenant,
        InvoiceCreate(
            customer_id=cust_anita.id,
            place_of_supply_state="19",
            pricing_mode=PricingMode.TAX_EXCLUSIVE,
            notes="Festival groceries order",
            items=[
                InvoiceItemCreate(
                    product_id=p_tea.id,
                    description="Tata Tea Gold - 250 g",
                    hsn_sac="0902",
                    quantity=Decimal("10.000"),
                    unit_price=Decimal("123.81"),
                    tax_rate=Decimal("5.00"),
                ),
            ],
        ),
    )
    await billing.finalize_invoice(tenant, inv2.id)

    finance = FinanceService(db)
    await finance.create_expense(
        tenant,
        ExpenseCreate(
            vendor_name="CESC Kolkata Power",
            category="Utilities",
            amount=Decimal("2400.00"),
            tax_amount=Decimal("0.00"),
            payment_method=InvoicePaymentMethod.BANK_TRANSFER,
            notes="Monthly shop electricity bill",
        ),
    )
    await finance.create_expense(
        tenant,
        ExpenseCreate(
            vendor_name="College Street Market Trust",
            category="Rent",
            amount=Decimal("5600.00"),
            tax_amount=Decimal("0.00"),
            payment_method=InvoicePaymentMethod.BANK_TRANSFER,
            notes="Shop & godown rent",
        ),
    )

    # 1 Pending AI Reorder Proposal in agent_approvals ready to Approve & Execute
    inv_repo = InventoryRepository(db)
    warehouse = await inv_repo.get_default_warehouse(tenant)
    approvals = ApprovalService(db)
    await approvals.create_proposal(
        tenant,
        agent_run_id=None,
        requested_by_agent="supplier_agent",
        action_type=ApprovalActionType.CREATE_PURCHASE_ORDER,
        title="Reorder PO for Gopal Traders (2 low-stock SKUs)",
        summary=(
            "Draft Purchase Order for Aashirvaad Atta 5 kg (10 kg) & Toor Dal Premium 1 kg "
            "(12 kg) from preferred supplier Gopal Traders to restore safe shelf buffer."
        ),
        proposed_payload={
            "supplier_id": str(sup_gopal.id),
            "warehouse_id": str(warehouse.id) if warehouse else None,
            "notes": "AI low-stock reorder proposal for Sharma Kirana & General Store",
            "items": [
                {
                    "product_id": str(p_atta.id),
                    "quantity": "10.000",
                    "unit_cost": "218.00",
                    "tax_rate": "5.00",
                },
                {
                    "product_id": str(p_toor.id),
                    "quantity": "12.000",
                    "unit_cost": "138.00",
                    "tax_rate": "5.00",
                },
            ],
        },
        idempotency_key=f"demo-po-gopal-{biz.id}",
    )
    await db.commit()
