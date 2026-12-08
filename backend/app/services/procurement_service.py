from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.core.tenant_context import TenantContext
from app.models.agents import NotificationEvent
from app.models.catalog import Product
from app.models.inventory import MovementType
from app.models.procurement import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    SupplierProduct,
)
from app.repositories.audit_repo import AuditRepository
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.inventory_repo import InventoryRepository
from app.repositories.parties_repo import PartiesRepository
from app.repositories.sales_repo import SalesRepository
from app.schemas.procurement import (
    PurchaseOrderCreate,
    PurchaseOrderItemResponse,
    PurchaseOrderResponse,
    SupplierProductCreate,
    SupplierProductResponse,
)
from app.services.tax_service import q2


class ProcurementService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.parties = PartiesRepository(db)
        self.catalog = CatalogRepository(db)
        self.inventory = InventoryRepository(db)
        self.sales = SalesRepository(db)
        self.audit = AuditRepository(db)

    # --- Supplier Products ---
    async def list_supplier_products(
        self, tenant: TenantContext, supplier_id: uuid.UUID
    ) -> List[SupplierProductResponse]:
        supplier = await self.parties.get_supplier(tenant, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found")

        stmt = (
            select(SupplierProduct)
            .options(
                selectinload(SupplierProduct.supplier),
                selectinload(SupplierProduct.product),
            )
            .where(
                SupplierProduct.business_id == tenant.business_id,
                SupplierProduct.supplier_id == supplier_id,
            )
            .order_by(SupplierProduct.created_at.desc())
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return [self._to_sp_response(sp) for sp in rows]

    async def upsert_supplier_product(
        self,
        tenant: TenantContext,
        supplier_id: uuid.UUID,
        payload: SupplierProductCreate,
    ) -> SupplierProductResponse:
        supplier = await self.parties.get_supplier(tenant, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found")

        product = await self.catalog.get_product(tenant, payload.product_id)
        if product is None:
            raise NotFoundError("Product not found")

        if payload.is_preferred:
            await self.db.execute(
                update(SupplierProduct)
                .where(
                    SupplierProduct.business_id == tenant.business_id,
                    SupplierProduct.product_id == payload.product_id,
                )
                .values(is_preferred=False)
            )

        existing = (
            await self.db.execute(
                select(SupplierProduct).where(
                    SupplierProduct.business_id == tenant.business_id,
                    SupplierProduct.supplier_id == supplier_id,
                    SupplierProduct.product_id == payload.product_id,
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            existing.supplier_sku = (
                payload.supplier_sku.strip() if payload.supplier_sku else None
            )
            existing.unit_cost = q2(payload.unit_cost)
            existing.lead_time_days = payload.lead_time_days
            existing.is_preferred = payload.is_preferred
            sp = existing
        else:
            sp = SupplierProduct(
                business_id=tenant.business_id,
                supplier_id=supplier_id,
                product_id=payload.product_id,
                supplier_sku=payload.supplier_sku.strip()
                if payload.supplier_sku
                else None,
                unit_cost=q2(payload.unit_cost),
                lead_time_days=payload.lead_time_days,
                is_preferred=payload.is_preferred,
            )
            self.db.add(sp)

        await self.db.commit()
        loaded = (
            await self.db.execute(
                select(SupplierProduct)
                .options(
                    selectinload(SupplierProduct.supplier),
                    selectinload(SupplierProduct.product),
                )
                .where(SupplierProduct.id == sp.id)
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        return self._to_sp_response(loaded)

    # --- Purchase Orders ---
    async def list_purchase_orders(
        self, tenant: TenantContext
    ) -> List[PurchaseOrderResponse]:
        stmt = (
            select(PurchaseOrder)
            .options(
                selectinload(PurchaseOrder.supplier),
                selectinload(PurchaseOrder.warehouse),
                selectinload(PurchaseOrder.items)
                .selectinload(PurchaseOrderItem.product)
                .selectinload(Product.unit),
            )
            .where(PurchaseOrder.business_id == tenant.business_id)
            .order_by(PurchaseOrder.created_at.desc())
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return [self._to_po_response(po) for po in rows]

    async def get_purchase_order(
        self, tenant: TenantContext, po_id: uuid.UUID, *, for_update: bool = False
    ) -> Optional[PurchaseOrder]:
        stmt = (
            select(PurchaseOrder)
            .options(
                selectinload(PurchaseOrder.supplier),
                selectinload(PurchaseOrder.warehouse),
                selectinload(PurchaseOrder.items)
                .selectinload(PurchaseOrderItem.product)
                .selectinload(Product.unit),
            )
            .where(
                PurchaseOrder.id == po_id,
                PurchaseOrder.business_id == tenant.business_id,
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        stmt = stmt.execution_options(populate_existing=True)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create_purchase_order_in_tx(
        self,
        tenant: TenantContext,
        payload: PurchaseOrderCreate,
        *,
        status: PurchaseOrderStatus = PurchaseOrderStatus.APPROVED,
        approved_by: Optional[uuid.UUID] = None,
        approved_at: Optional[datetime] = None,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> PurchaseOrder:
        """Create a PurchaseOrder inside the caller's DB transaction."""
        supplier = await self.parties.get_supplier(tenant, payload.supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found")

        if payload.branch_id is not None:
            branch = await self.sales.get_branch(tenant, payload.branch_id)
        else:
            branch = await self.sales.get_default_branch(tenant)
        if branch is None:
            raise NotFoundError("Branch not found")

        if payload.warehouse_id is not None:
            warehouse = await self.inventory.get_warehouse(
                tenant, payload.warehouse_id
            )
        else:
            warehouse = await self.inventory.get_default_warehouse(tenant)
        if warehouse is None:
            raise NotFoundError("Warehouse not found")

        count = (
            await self.db.execute(
                select(func.count(PurchaseOrder.id)).where(
                    PurchaseOrder.business_id == tenant.business_id
                )
            )
        ).scalar_one()
        now = datetime.now(timezone.utc)
        po_number = f"PO-{now.year}-{int(count) + 1:04d}"

        subtotal = Decimal("0.00")
        tax_amount = Decimal("0.00")
        po_items: List[PurchaseOrderItem] = []

        for item in payload.items:
            product = await self.catalog.get_product(tenant, item.product_id)
            if product is None:
                raise NotFoundError(f"Product {item.product_id} not found")
            unit_cost = (
                q2(item.unit_cost)
                if item.unit_cost is not None
                else q2(product.cost_price)
            )
            tax_rate = (
                q2(item.tax_rate)
                if item.tax_rate is not None
                else q2(product.tax_rate)
            )
            line_sub = q2(item.quantity * unit_cost)
            line_tax = q2(line_sub * tax_rate / Decimal("100"))
            line_total = q2(line_sub + line_tax)
            subtotal += line_sub
            tax_amount += line_tax

            po_items.append(
                PurchaseOrderItem(
                    product_id=product.id,
                    quantity=item.quantity,
                    unit_cost=unit_cost,
                    tax_rate=tax_rate,
                    line_total=line_total,
                )
            )

        po = PurchaseOrder(
            business_id=tenant.business_id,
            branch_id=branch.id,
            warehouse_id=warehouse.id,
            supplier_id=supplier.id,
            po_number=po_number,
            status=status,
            subtotal=q2(subtotal),
            tax_amount=q2(tax_amount),
            total_amount=q2(subtotal + tax_amount),
            notes=payload.notes.strip() if payload.notes else None,
            approved_by=approved_by or (tenant.user_id if status == PurchaseOrderStatus.APPROVED else None),
            approved_at=approved_at or (now if status == PurchaseOrderStatus.APPROVED else None),
            created_by=tenant.user_id,
        )
        self.db.add(po)
        await self.db.flush()

        for pi in po_items:
            pi.purchase_order_id = po.id
            self.db.add(pi)

        if status == PurchaseOrderStatus.APPROVED:
            self.db.add(
                NotificationEvent(
                    business_id=tenant.business_id,
                    channel="supplier_po_dispatch_simulated",
                    recipient_count=1,
                    subject=f"Purchase Order {po.po_number} to {supplier.name}",
                    message_body=f"PO {po.po_number} approved for total INR {po.total_amount}.",
                    status="logged",
                    reference_type="purchase_order",
                    reference_id=str(po.id),
                    payload={"supplier_id": str(supplier.id), "po_number": po.po_number},
                    created_by=tenant.user_id,
                )
            )

        await self.audit.append(
            action="purchase_order.created",
            entity_type="purchase_order",
            entity_id=str(po.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={
                "po_number": po.po_number,
                "supplier_id": str(supplier.id),
                "total_amount": str(po.total_amount),
                "status": po.status.value,
            },
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.flush()
        return po

    async def create_purchase_order(
        self,
        tenant: TenantContext,
        payload: PurchaseOrderCreate,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> PurchaseOrderResponse:
        po = await self.create_purchase_order_in_tx(
            tenant,
            payload,
            status=PurchaseOrderStatus.APPROVED,
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        loaded = await self.get_purchase_order(tenant, po.id)
        assert loaded is not None
        return self._to_po_response(loaded)

    async def receive_purchase_order(
        self,
        tenant: TenantContext,
        po_id: uuid.UUID,
        *,
        request_id: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> PurchaseOrderResponse:
        po = await self.get_purchase_order(tenant, po_id, for_update=True)
        if po is None:
            raise NotFoundError("Purchase order not found")
        if po.status == PurchaseOrderStatus.RECEIVED:
            raise ConflictError("Purchase order has already been received")
        if po.status == PurchaseOrderStatus.CANCELLED:
            raise ConflictError("Cancelled purchase order cannot be received")

        qty_by_product: Dict[uuid.UUID, Decimal] = defaultdict(
            lambda: Decimal("0.000")
        )
        for item in po.items:
            qty_by_product[item.product_id] += item.quantity

        for pid in sorted(qty_by_product.keys()):
            qty = qty_by_product[pid]
            balance = await self.inventory.get_or_create_balance_for_update(
                tenant, product_id=pid, warehouse_id=po.warehouse_id
            )
            balance.quantity = balance.quantity + qty
            await self.inventory.record_movement(
                tenant,
                product_id=pid,
                warehouse_id=po.warehouse_id,
                movement_type=MovementType.PURCHASE_IN,
                quantity_delta=qty,
                reference_type="purchase_order",
                reference_id=str(po.id),
                notes=f"Received PO {po.po_number}",
            )

        po.status = PurchaseOrderStatus.RECEIVED

        await self.audit.append(
            action="purchase_order.received",
            entity_type="purchase_order",
            entity_id=str(po.id),
            business_id=tenant.business_id,
            user_id=tenant.user_id,
            details={"po_number": po.po_number, "item_count": len(po.items)},
            request_id=request_id,
            ip_address=ip_address,
        )

        await self.db.commit()
        loaded = await self.get_purchase_order(tenant, po.id)
        assert loaded is not None
        return self._to_po_response(loaded)

    @staticmethod
    def _to_sp_response(sp: SupplierProduct) -> SupplierProductResponse:
        return SupplierProductResponse(
            id=sp.id,
            business_id=sp.business_id,
            supplier_id=sp.supplier_id,
            supplier_name=sp.supplier.name,
            product_id=sp.product_id,
            product_name=sp.product.name,
            sku=sp.product.sku,
            supplier_sku=sp.supplier_sku,
            unit_cost=sp.unit_cost,
            lead_time_days=sp.lead_time_days,
            is_preferred=sp.is_preferred,
            created_at=sp.created_at,
        )

    @staticmethod
    def _to_po_response(po: PurchaseOrder) -> PurchaseOrderResponse:
        return PurchaseOrderResponse(
            id=po.id,
            business_id=po.business_id,
            branch_id=po.branch_id,
            warehouse_id=po.warehouse_id,
            warehouse_name=po.warehouse.name,
            supplier_id=po.supplier_id,
            supplier_name=po.supplier.name,
            po_number=po.po_number,
            status=po.status,
            subtotal=po.subtotal,
            tax_amount=po.tax_amount,
            total_amount=po.total_amount,
            notes=po.notes,
            approved_by=po.approved_by,
            approved_at=po.approved_at,
            created_by=po.created_by,
            created_at=po.created_at,
            items=[
                PurchaseOrderItemResponse(
                    id=it.id,
                    product_id=it.product_id,
                    product_name=it.product.name,
                    sku=it.product.sku,
                    unit_symbol=it.product.unit.symbol,
                    quantity=it.quantity,
                    unit_cost=it.unit_cost,
                    tax_rate=it.tax_rate,
                    line_total=it.line_total,
                )
                for it in po.items
            ],
        )
