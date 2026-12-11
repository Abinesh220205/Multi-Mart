"""Stock levels, reservations and the stock-movement ledger.

Overselling protection (belt and braces):
  * rows are locked with SELECT ... FOR UPDATE in deterministic order before any change,
  * availability is re-checked after the lock,
  * CHECK constraints (on_hand >= 0, reserved >= 0, reserved <= on_hand) reject impossible states at DB level.
"""
from __future__ import annotations

import uuid
from typing import Iterable

from sqlalchemy import func, select

from app.core.errors import BadRequest, Conflict
from app.core.permissions import INVENTORY_WRITE
from app.models.inventory import Inventory, StockMovement
from app.models.order import Order
from app.models.product import ProductVariant
from app.repositories.catalog import InventoryRepository, ProductRepository
from app.schemas.catalog import InventoryAdjust, InventoryOut
from app.schemas.common import PageParams
from app.services.base import BaseService
from app.tasks.notifications import check_low_stock


class InsufficientStock(Conflict):
    code = "insufficient_stock"


class InventoryService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        self.repo = InventoryRepository(self.db, self.tenant_id)

    # ------------------------------------------------------------ low-level ledger
    def _apply(
        self,
        inv: Inventory,
        movement_type: str,
        *,
        on_hand: int = 0,
        reserved: int = 0,
        ref_type: str | None = None,
        ref_id: object = None,
        note: str | None = None,
    ) -> None:
        new_on_hand = inv.quantity_on_hand + on_hand
        new_reserved = inv.quantity_reserved + reserved
        if new_on_hand < 0 or new_reserved < 0 or new_reserved > new_on_hand:
            raise InsufficientStock("Not enough stock available", details={"variant_id": str(inv.variant_id)})
        inv.quantity_on_hand = new_on_hand
        inv.quantity_reserved = new_reserved
        self.db.add(
            StockMovement(
                tenant_id=self.tenant_id,
                inventory_id=inv.id,
                product_id=inv.product_id,
                variant_id=inv.variant_id,
                movement_type=movement_type,
                quantity_change=on_hand,
                reserved_change=reserved,
                on_hand_after=new_on_hand,
                reserved_after=new_reserved,
                reference_type=ref_type,
                reference_id=str(ref_id) if ref_id is not None else None,
                note=note,
                created_by=self.ctx.user.id if self.ctx.user else None,
            )
        )

    def create_for_variant(self, product_id: uuid.UUID, variant_id: uuid.UUID, quantity: int, threshold: int | None) -> Inventory:
        inv = Inventory(
            tenant_id=self.tenant_id,
            product_id=product_id,
            variant_id=variant_id,
            quantity_on_hand=0,
            quantity_reserved=0,
            low_stock_threshold=threshold if threshold is not None else 5,
        )
        self.db.add(inv)
        self.db.flush()
        if quantity:
            self._apply(inv, "initial", on_hand=quantity, note="Initial stock")
        return inv

    # ------------------------------------------------------------ order-driven operations
    def reserve(self, items: Iterable[tuple[uuid.UUID, int, str]], order: Order) -> dict[uuid.UUID, Inventory]:
        """Reserve stock for ``(variant_id, qty, product_name)`` lines. Raises InsufficientStock (409)."""
        items = list(items)
        rows = self.repo.for_variants([i[0] for i in items], lock=True)
        for variant_id, qty, name in items:
            inv = rows.get(variant_id)
            if inv is None or inv.available < qty:
                available = inv.available if inv else 0
                raise InsufficientStock(
                    f"Only {max(available, 0)} unit(s) of '{name}' available",
                    details={"variant_id": str(variant_id), "available": max(available, 0)},
                )
        for variant_id, qty, _ in items:
            self._apply(rows[variant_id], "reservation", reserved=qty, ref_type="order", ref_id=order.id, note=order.order_number)
        return rows

    def _order_rows(self, order: Order) -> dict[uuid.UUID, Inventory]:
        return self.repo.for_variants([i.variant_id for i in order.items], lock=True)

    def commit_reserved(self, order: Order) -> None:
        """Payment confirmed / COD placed: reserved units leave the shelf."""
        rows = self._order_rows(order)
        for item in order.items:
            self._apply(rows[item.variant_id], "sale", on_hand=-item.quantity, reserved=-item.quantity, ref_type="order", ref_id=order.id, note=order.order_number)
        order.stock_state = "committed"

    def release_reserved(self, order: Order, note: str = "Order cancelled") -> None:
        rows = self._order_rows(order)
        for item in order.items:
            self._apply(rows[item.variant_id], "reservation_release", reserved=-item.quantity, ref_type="order", ref_id=order.id, note=note)
        order.stock_state = "released"

    def restock(self, order: Order, movement_type: str, note: str) -> None:
        rows = self._order_rows(order)
        for item in order.items:
            self._apply(rows[item.variant_id], movement_type, on_hand=item.quantity, ref_type="order", ref_id=order.id, note=note)
        order.stock_state = "released"

    # ------------------------------------------------------------ manual adjustments
    def _out(self, inv: Inventory, product_name: str, variant_name: str, sku: str) -> InventoryOut:
        return InventoryOut(
            id=inv.id,
            product_id=inv.product_id,
            variant_id=inv.variant_id,
            product_name=product_name,
            variant_name=variant_name,
            sku=sku,
            quantity_on_hand=inv.quantity_on_hand,
            quantity_reserved=inv.quantity_reserved,
            available=inv.available,
            low_stock_threshold=inv.low_stock_threshold,
            is_low=inv.is_low,
        )

    def adjust(self, product_id: uuid.UUID, data: InventoryAdjust) -> list[InventoryOut]:
        self.ctx.require(INVENTORY_WRITE)
        product = ProductRepository(self.db, self.tenant_id).get_or_404(product_id)
        variants = list(self.db.scalars(
            select(ProductVariant).where(
                ProductVariant.tenant_id == self.tenant_id, ProductVariant.product_id == product.id, ProductVariant.deleted_at.is_(None)
            ).order_by(ProductVariant.created_at)
        ).unique().all())
        if data.variant_id:
            variant = next((v for v in variants if v.id == data.variant_id), None)
        else:
            variant = next((v for v in variants if v.is_default), variants[0] if variants else None)
        if variant is None:
            raise BadRequest("Variant not found for this product", code="variant_not_found")
        if data.quantity_change is not None and data.set_quantity is not None:
            raise BadRequest("Provide either quantity_change or set_quantity, not both", code="ambiguous_adjustment")
        if data.quantity_change is None and data.set_quantity is None and data.low_stock_threshold is None:
            raise BadRequest("Nothing to update", code="empty_adjustment")

        inv = self.repo.for_variants([variant.id], lock=True).get(variant.id)
        if inv is None:
            inv = self.create_for_variant(product.id, variant.id, 0, None)
        delta = 0
        if data.set_quantity is not None:
            delta = data.set_quantity - inv.quantity_on_hand
        elif data.quantity_change is not None:
            delta = data.quantity_change
        if delta:
            if inv.quantity_on_hand + delta < inv.quantity_reserved:
                raise Conflict(
                    f"Cannot reduce stock below the {inv.quantity_reserved} unit(s) reserved for pending orders",
                    code="below_reserved",
                )
            self._apply(inv, "adjustment", on_hand=delta, ref_type="manual", note=data.reason)
        if data.low_stock_threshold is not None:
            inv.low_stock_threshold = data.low_stock_threshold
        self.audit("inventory.adjusted", "inventory", inv.id, {"variant_id": variant.id, "delta": delta, "reason": data.reason})
        self.db.commit()
        self.ctx.defer(check_low_stock, [variant.id])
        return [self._out(inv, product.name, variant.name, variant.sku)]

    # ------------------------------------------------------------ reads
    def list(self, q: str | None, low_stock: bool | None, params: PageParams) -> tuple[list[InventoryOut], int]:
        stmt = self.repo.listing(q=q, low_stock=low_stock)
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.execute(stmt.limit(params.page_size).offset(params.offset)).all()
        return [self._out(inv, pname, vname, sku) for inv, pname, vname, sku in rows], int(total)

    def product_stock(self, product_id: uuid.UUID) -> list[InventoryOut]:
        ProductRepository(self.db, self.tenant_id).get_or_404(product_id)
        stmt = self.repo.listing(q=None, low_stock=None).where(Inventory.product_id == product_id)
        return [self._out(inv, p, v, s) for inv, p, v, s in self.db.execute(stmt).all()]

    def movements(self, product_id: uuid.UUID | None, params: PageParams) -> tuple[list[StockMovement], int]:
        if product_id:
            ProductRepository(self.db, self.tenant_id).get_or_404(product_id)
        stmt = self.repo.movements(product_id)
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.scalars(stmt.limit(params.page_size).offset(params.offset)).all()
        return list(rows), int(total)
