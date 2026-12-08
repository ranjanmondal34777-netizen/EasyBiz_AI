from datetime import datetime
from decimal import Decimal
from typing import List, Optional
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.catalog import Product
from app.models.inventory import MovementType
from app.repositories.audit_repo import AuditRepository
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.catalog import (
    CategoryCreate,
    CategoryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    UnitCreate,
    UnitResponse,
)


class CatalogService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.catalog = CatalogRepository(db)
        self.inventory = InventoryRepository(db)
        self.audit = AuditRepository(db)

    # --- Categories ---
    async def list_categories(self, tenant: TenantContext) -> List[CategoryResponse]:
        rows = await self.catalog.list_categories(tenant)
        return [CategoryResponse.model_validate(c) for c in rows]

    async def create_category(
        self, tenant: TenantContext, payload: CategoryCreate
    ) -> CategoryResponse:
        existing = await self.catalog.get_category_by_name(tenant, payload.name)
        if existing is not None:
            raise ConflictError(f"Category '{payload.name}' already exists")
        category = await self.catalog.create_category(
            tenant, name=payload.name, description=payload.description
        )
        await self.db.commit()
        await self.db.refresh(category)
        return CategoryResponse.model_validate(category)

    # --- Units ---
    async def list_units(self, tenant: TenantContext) -> List[UnitResponse]:
        rows = await self.catalog.list_units(tenant)
        return [UnitResponse.model_validate(u) for u in rows]

    async def create_unit(
        self, tenant: TenantContext, payload: UnitCreate
    ) -> UnitResponse:
        existing = await self.catalog.get_unit_by_symbol(tenant, payload.symbol)
        if existing is not None:
            raise ConflictError(f"Unit symbol '{payload.symbol}' already exists")
        unit = await self.catalog.create_unit(
            tenant, name=payload.name, symbol=payload.symbol
        )
        await self.db.commit()
        await self.db.refresh(unit)
        return UnitResponse.model_validate(unit)

    # --- Products ---
    async def list_products(
        self,
        tenant: TenantContext,
        *,
        search: Optional[str] = None,
        low_stock_only: bool = False,
        expiring_soon_only: bool = False,
        include_inactive: bool = False,
    ) -> List[ProductResponse]:
        rows = await self.catalog.list_products_with_stock(
            tenant,
            search=search,
            low_stock_only=low_stock_only,
            expiring_soon_only=expiring_soon_only,
            include_inactive=include_inactive,
        )
        return [
            self._to_product_response(product, stock) for product, stock in rows
        ]

    async def create_product(
        self,
        tenant: TenantContext,
        payload: ProductCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> ProductResponse:
        existing_sku = await self.catalog.get_product_by_sku(tenant, payload.sku)
        if existing_sku is not None:
            raise ConflictError(f"SKU '{payload.sku}' already exists in this business")

        if payload.category_id is not None:
            cat = await self.catalog.get_category(tenant, payload.category_id)
            if cat is None:
                raise NotFoundError("Category not found")

        if payload.unit_id is not None:
            unit = await self.catalog.get_unit(tenant, payload.unit_id)
            if unit is None:
                raise NotFoundError("Unit not found")
        else:
            unit = await self.catalog.get_unit_by_symbol(tenant, "pcs")
            if unit is None:
                raise NotFoundError("Default unit 'pcs' not found; create a unit first")

        product = Product(
            business_id=tenant.business_id,
            category_id=payload.category_id,
            unit_id=unit.id,
            sku=payload.sku.strip(),
            barcode=payload.barcode.strip() if payload.barcode else None,
            hsn_sac=payload.hsn_sac.strip() if payload.hsn_sac else None,
            batch_number=payload.batch_number.strip() if payload.batch_number else None,
            expiry_date=payload.expiry_date,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            cost_price=payload.cost_price,
            selling_price=payload.selling_price,
            tax_rate=payload.tax_rate,
            reorder_level=payload.reorder_level,
        )
        self.db.add(product)
        await self.db.flush()

        current_stock = Decimal("0.000")
        if payload.opening_stock > Decimal("0.000"):
            if payload.warehouse_id is not None:
                warehouse = await self.inventory.get_warehouse(
                    tenant, payload.warehouse_id
                )
            else:
                warehouse = await self.inventory.get_default_warehouse(tenant)
            if warehouse is None:
                raise NotFoundError("Warehouse not found")

            balance = await self.inventory.get_or_create_balance_for_update(
                tenant, product_id=product.id, warehouse_id=warehouse.id
            )
            balance.quantity = balance.quantity + payload.opening_stock
            current_stock = balance.quantity

            await self.inventory.record_movement(
                tenant,
                product_id=product.id,
                warehouse_id=warehouse.id,
                movement_type=MovementType.OPENING_STOCK,
                quantity_delta=payload.opening_stock,
                reference_type="product",
                reference_id=str(product.id),
                notes="Initial opening stock",
            )

        await self.audit.append(
            action="product.created",
            entity_type="product",
            entity_id=str(product.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "sku": product.sku,
                "name": product.name,
                "opening_stock": str(current_stock),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        loaded = await self.catalog.get_product(tenant, product.id)
        assert loaded is not None
        return self._to_product_response(loaded, current_stock)

    async def update_product(
        self,
        tenant: TenantContext,
        product_id: uuid.UUID,
        payload: ProductUpdate,
    ) -> ProductResponse:
        product = await self.catalog.get_product(tenant, product_id)
        if product is None:
            raise NotFoundError("Product not found")

        data = payload.model_dump(exclude_unset=True)

        if "sku" in data and data["sku"] is not None:
            new_sku = data["sku"].strip()
            if new_sku.lower() != product.sku.lower():
                dup = await self.catalog.get_product_by_sku(tenant, new_sku)
                if dup is not None:
                    raise ConflictError(f"SKU '{new_sku}' already exists")
            product.sku = new_sku

        if "category_id" in data and data["category_id"] is not None:
            cat = await self.catalog.get_category(tenant, data["category_id"])
            if cat is None:
                raise NotFoundError("Category not found")
            product.category_id = data["category_id"]
        elif "category_id" in data:
            product.category_id = None

        if "unit_id" in data and data["unit_id"] is not None:
            unit = await self.catalog.get_unit(tenant, data["unit_id"])
            if unit is None:
                raise NotFoundError("Unit not found")
            product.unit_id = data["unit_id"]

        for field in (
            "barcode",
            "hsn_sac",
            "batch_number",
            "expiry_date",
            "name",
            "description",
            "cost_price",
            "selling_price",
            "tax_rate",
            "reorder_level",
            "is_active",
        ):
            if field in data:
                val = data[field]
                if isinstance(val, str):
                    val = val.strip() or None if field in ("barcode", "hsn_sac", "batch_number") else val.strip()
                setattr(product, field, val)

        await self.db.commit()
        loaded = await self.catalog.get_product(tenant, product.id)
        assert loaded is not None
        total_stock = await self.catalog.get_product_total_stock(tenant, product.id)
        return self._to_product_response(loaded, total_stock)

    async def deactivate_product(
        self,
        tenant: TenantContext,
        product_id: uuid.UUID,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> None:
        product = await self.catalog.get_product(tenant, product_id)
        if product is None:
            raise NotFoundError("Product not found")
        product.is_active = False
        await self.audit.append(
            action="product.deleted",
            entity_type="product",
            entity_id=str(product.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={"sku": product.sku, "name": product.name},
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

    @staticmethod
    def _to_product_response(
        product: Product, total_stock: Decimal
    ) -> ProductResponse:
        today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        days_to_expiry: Optional[int] = (
            (product.expiry_date - today_ist).days
            if product.expiry_date is not None
            else None
        )
        is_expired = days_to_expiry is not None and days_to_expiry < 0
        is_expiring_soon = days_to_expiry is not None and 0 <= days_to_expiry <= 15
        return ProductResponse(
            id=product.id,
            business_id=product.business_id,
            category_id=product.category_id,
            category_name=product.category.name if product.category else None,
            unit_id=product.unit_id,
            unit_symbol=product.unit.symbol,
            sku=product.sku,
            barcode=product.barcode,
            hsn_sac=product.hsn_sac,
            batch_number=product.batch_number,
            expiry_date=product.expiry_date,
            days_to_expiry=days_to_expiry,
            is_expired=is_expired,
            is_expiring_soon=is_expiring_soon,
            name=product.name,
            description=product.description,
            cost_price=product.cost_price,
            selling_price=product.selling_price,
            tax_rate=product.tax_rate,
            reorder_level=product.reorder_level,
            current_stock=total_stock,
            is_low_stock=total_stock <= product.reorder_level,
            is_active=product.is_active,
            created_at=product.created_at,
            updated_at=product.updated_at,
        )
