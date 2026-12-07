from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.inventory import MovementType
from app.repositories.audit_repo import AuditRepository
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.inventory import (
    StockBalanceResponse,
    StockMovementCreate,
    StockMovementResponse,
    WarehouseResponse,
)


class InventoryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.catalog = CatalogRepository(db)
        self.inventory = InventoryRepository(db)
        self.audit = AuditRepository(db)

    async def list_warehouses(
        self, tenant: TenantContext
    ) -> List[WarehouseResponse]:
        rows = await self.inventory.list_warehouses(tenant)
        return [WarehouseResponse.model_validate(w) for w in rows]

    async def list_stock(
        self,
        tenant: TenantContext,
        *,
        warehouse_id: Optional[uuid.UUID] = None,
        low_stock_only: bool = False,
    ) -> List[StockBalanceResponse]:
        rows = await self.inventory.list_stock_balances(
            tenant, warehouse_id=warehouse_id, low_stock_only=low_stock_only
        )
        return [
            StockBalanceResponse(
                id=bal.id,
                business_id=bal.business_id,
                product_id=product.id,
                product_name=product.name,
                sku=product.sku,
                barcode=product.barcode,
                unit_symbol=unit.symbol,
                warehouse_id=warehouse.id,
                warehouse_name=warehouse.name,
                quantity=bal.quantity,
                reorder_level=product.reorder_level,
                is_low_stock=bal.quantity <= product.reorder_level,
                updated_at=bal.updated_at,
            )
            for bal, product, unit, warehouse in rows
        ]

    async def record_movement(
        self,
        tenant: TenantContext,
        payload: StockMovementCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> StockMovementResponse:
        product = await self.catalog.get_product(tenant, payload.product_id)
        if product is None:
            raise NotFoundError("Product not found")

        if payload.warehouse_id is not None:
            warehouse = await self.inventory.get_warehouse(
                tenant, payload.warehouse_id
            )
        else:
            warehouse = await self.inventory.get_default_warehouse(tenant)
        if warehouse is None:
            raise NotFoundError("Warehouse not found")

        if payload.movement_type in ("opening_stock", "purchase_in") and payload.quantity_delta <= Decimal("0"):
            raise AppException(
                message=f"quantity_delta must be positive for {payload.movement_type}",
                status_code=422,
                code="invalid_stock_delta",
            )

        balance = await self.inventory.get_or_create_balance_for_update(
            tenant, product_id=product.id, warehouse_id=warehouse.id
        )
        new_quantity = balance.quantity + payload.quantity_delta
        if new_quantity < Decimal("0.000"):
            raise AppException(
                message=(
                    f"Insufficient stock for '{product.name}': "
                    f"available {balance.quantity}, adjustment {payload.quantity_delta}"
                ),
                status_code=422,
                code="insufficient_stock",
            )

        balance.quantity = new_quantity
        movement = await self.inventory.record_movement(
            tenant,
            product_id=product.id,
            warehouse_id=warehouse.id,
            movement_type=MovementType(payload.movement_type),
            quantity_delta=payload.quantity_delta,
            reference_type="manual",
            notes=payload.notes.strip(),
        )

        await self.audit.append(
            action="inventory.movement_recorded",
            entity_type="stock_movement",
            entity_id=str(movement.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "product_id": str(product.id),
                "warehouse_id": str(warehouse.id),
                "movement_type": payload.movement_type,
                "quantity_delta": str(payload.quantity_delta),
                "new_quantity": str(new_quantity),
                "notes": payload.notes.strip(),
            },
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        await self.db.refresh(movement)
        return StockMovementResponse.model_validate(movement)
