"""Order lifecycle: checkout, status machine, cancellation/returns, stock and coupon side effects."""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.database import as_aware, utcnow
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import ORDERS_ASSIGN, ORDERS_READ, ORDERS_READ_ASSIGNED, ORDERS_UPDATE
from app.models.coupon import CouponUsage
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatusHistory, Shipment
from app.models.tenant import TenantMember
from app.repositories.sales import AddressRepository, OrderRepository
from app.schemas.commerce import (
    OrderCreate,
    OrderDetail,
    OrderItemOut,
    OrderStatusUpdate,
    OrderSummary,
    ShipmentOut,
    StatusHistoryOut,
)
from app.schemas.common import PageParams
from app.services.base import BaseService
from app.services.cart_service import CartService
from app.services.coupon_service import CouponService
from app.services.inventory_service import InventoryService
from app.services.pricing import compute_totals
from app.tasks.notifications import check_low_stock, notify_order_placed, notify_order_status

TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"PROCESSING", "CANCELLED"},
    "PROCESSING": {"SHIPPED", "CANCELLED"},
    "SHIPPED": {"DELIVERED"},
    "DELIVERED": {"RETURN_REQUESTED"},
    "RETURN_REQUESTED": {"RETURNED", "DELIVERED"},
    "RETURNED": {"REFUNDED"},
    "CANCELLED": {"REFUNDED"},
    "REFUNDED": set(),
}
CUSTOMER_CANCELLABLE = {"PENDING", "CONFIRMED"}
RETURN_WINDOW_DAYS = 14


class OrderService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        self.repo = OrderRepository(self.db, self.tenant_id)
        self.inventory = InventoryService(ctx, self.tenant_id)

    # ------------------------------------------------------------ serialisation
    def summary(self, o: Order, item_count: int = 0) -> OrderSummary:
        return OrderSummary(
            id=o.id, order_number=o.order_number, status=o.status, payment_status=o.payment_status,
            payment_method=o.payment_method, total=o.total, currency=o.currency, customer_id=o.customer_id,
            customer_name=o.customer.full_name if o.customer else None, customer_email=o.customer.email if o.customer else None,
            assigned_to_id=o.assigned_to_id, item_count=item_count, placed_at=o.placed_at,
        )

    def detail(self, o: Order) -> OrderDetail:
        base = self.summary(o, sum(i.quantity for i in o.items)).model_dump()
        return OrderDetail(
            **base, subtotal=o.subtotal, discount_total=o.discount_total, tax_total=o.tax_total, shipping_total=o.shipping_total,
            coupon_code=o.coupon_code, shipping_address=o.shipping_address or {}, notes=o.notes, return_reason=o.return_reason,
            items=[OrderItemOut.model_validate(i) for i in o.items],
            shipment=ShipmentOut.model_validate(o.shipment) if o.shipment else None,
            history=[StatusHistoryOut.model_validate(h) for h in o.history], expires_at=o.expires_at,
        )

    # ------------------------------------------------------------ access scoping
    def _scope(self, stmt):
        ctx = self.ctx
        if ctx.role == "customer":
            return stmt.where(Order.customer_id == ctx.customer.id)  # type: ignore[union-attr]
        if ctx.has(ORDERS_READ):
            return stmt
        if ctx.has(ORDERS_READ_ASSIGNED):
            return stmt.where(Order.assigned_to_id == ctx.user.id)  # type: ignore[union-attr]
        raise Forbidden("Missing permission: orders:read", code="permission_denied")

    def _get_scoped(self, order_id: uuid.UUID, *, for_update: bool = False) -> Order:
        stmt = self._scope(self.repo.query().where(Order.id == order_id)).options(*self.repo.detail_options())
        if for_update:
            stmt = stmt.with_for_update()
        order = self.db.scalars(stmt).unique().first()
        if order is None:
            raise NotFound("Order not found", code="order_not_found")
        return order

    # ------------------------------------------------------------ reads
    def list(self, params: PageParams, *, status: str | None, payment_status: str | None, q: str | None, assigned_to: uuid.UUID | None,
             date_from: datetime | None, date_to: datetime | None, sort: str, customer_id: uuid.UUID | None = None) -> tuple[list[OrderSummary], int]:
        stmt = self._scope(self.repo.query())
        if status:
            stmt = stmt.where(Order.status == status.upper())
        if payment_status:
            stmt = stmt.where(Order.payment_status == payment_status)
        if assigned_to:
            stmt = stmt.where(Order.assigned_to_id == assigned_to)
        if customer_id:
            stmt = stmt.where(Order.customer_id == customer_id)
        if date_from:
            stmt = stmt.where(Order.placed_at >= date_from)
        if date_to:
            stmt = stmt.where(Order.placed_at <= date_to)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.join(Customer, Customer.id == Order.customer_id).where(
                or_(func.lower(Order.order_number).like(like), func.lower(Customer.email).like(like), func.lower(Customer.full_name).like(like))
            )
        order = {
            "newest": Order.placed_at.desc(), "oldest": Order.placed_at.asc(),
            "total_desc": Order.total.desc(), "total_asc": Order.total.asc(),
        }.get(sort, Order.placed_at.desc())
        orders, total = self.repo.paginate(stmt.order_by(order, Order.id), params)
        counts = self.repo.item_counts([o.id for o in orders])
        return [self.summary(o, counts.get(o.id, 0)) for o in orders], total

    def get(self, order_id: uuid.UUID) -> OrderDetail:
        return self.detail(self._get_scoped(order_id))

    # ------------------------------------------------------------ checkout
    def _new_number(self) -> str:
        prefix = (self.ctx.tenant.slug if self.ctx.tenant else "ORD")[:3].upper()
        for _ in range(8):
            number = f"{prefix}-{utcnow():%y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repo.number_exists(number):
                return number
        raise Conflict("Could not generate an order number, please retry", code="order_number_collision")

    def create_order(self, data: OrderCreate, idempotency_key: str | None = None) -> OrderDetail:
        cust, tenant = self.ctx.customer, self.ctx.tenant
        assert cust is not None and tenant is not None
        if idempotency_key:
            idempotency_key = idempotency_key.strip()[:80]
            existing = self.repo.by_idempotency_key(cust.id, idempotency_key)
            if existing:
                return self.detail(existing)

        ps = tenant.payment_settings or {}
        if data.payment_method == "cod" and not ps.get("cod_enabled", True):
            raise BadRequest("Cash on delivery is not available for this store", code="payment_method_disabled")
        if data.payment_method == "razorpay" and not ps.get("razorpay_enabled", True):
            raise BadRequest("Online payment is not available for this store", code="payment_method_disabled")
        address = AddressRepository(self.db, self.tenant_id).get_owned(data.address_id, cust.id)
        if address is None:
            raise NotFound("Address not found", code="address_not_found")

        carts = CartService(self.ctx, self.tenant_id)
        cart = carts.repo.for_customer(cust.id)
        if cart is None or not cart.items:
            raise BadRequest("Your cart is empty", code="cart_empty")
        lines, issues, _ = carts.priced_lines(cart)
        problems = {str(k): v for k, v in issues.items() if v}
        if problems or len(lines) != len(cart.items):
            raise Conflict("Some items in your cart are unavailable. Please review your cart.", code="cart_has_issues", details=problems)

        coupon, discount = None, None
        if cart.coupon_code:
            coupon, discount = CouponService(self.ctx, self.tenant_id).evaluate(cart.coupon_code, cust.id, lines, lock=True)
        totals = compute_totals(tenant, lines, discount or 0, coupon)  # type: ignore[arg-type]

        now = utcnow()
        order = Order(
            order_number=self._new_number(), customer_id=cust.id, status="PENDING", payment_status="unpaid",
            payment_method=data.payment_method, stock_state="reserved", currency=tenant.currency,
            subtotal=totals.subtotal, discount_total=totals.discount, tax_total=totals.tax, shipping_total=totals.shipping,
            total=totals.total, coupon_id=coupon.id if coupon else None, coupon_code=coupon.code if coupon else None,
            shipping_address={
                "full_name": address.full_name, "phone": address.phone, "line1": address.line1, "line2": address.line2,
                "city": address.city, "state": address.state, "postal_code": address.postal_code, "country": address.country,
            },
            notes=data.notes, idempotency_key=idempotency_key, placed_at=now,
            expires_at=now + timedelta(minutes=settings.PENDING_ORDER_TTL_MINUTES) if data.payment_method == "razorpay" else None,
        )
        self.repo.add(order)
        try:
            self.db.flush()
        except IntegrityError:  # concurrent duplicate submit with the same idempotency key
            self.db.rollback()
            existing = self.repo.by_idempotency_key(cust.id, idempotency_key) if idempotency_key else None
            if existing:
                return self.detail(existing)
            raise Conflict("Could not place the order, please retry", code="order_conflict")
        for l in lines:
            order.items.append(OrderItem(
                tenant_id=self.tenant_id, product_id=l.product.id, variant_id=l.variant.id, product_name=l.product.name,
                variant_name=None if l.variant.is_default else l.variant.name, sku=l.variant.sku, unit_price=l.unit_price,
                quantity=l.quantity, line_total=l.line_total,
            ))
        order.history.append(OrderStatusHistory(tenant_id=self.tenant_id, from_status=None, to_status="PENDING", note="Order placed"))
        self.db.flush()
        self.inventory.reserve([(l.variant.id, l.quantity, l.product.name) for l in lines], order)  # row-locks + oversell guard
        if coupon:
            self.db.add(CouponUsage(tenant_id=self.tenant_id, coupon_id=coupon.id, customer_id=cust.id, order_id=order.id,
                                    discount_amount=totals.discount))
        if data.payment_method == "cod":
            self._transition(order, "CONFIRMED", "Cash on delivery order confirmed", internal=True)
        cart.items.clear()
        cart.coupon_code = None
        self.audit("order.created", "order", order.id, {"number": order.order_number, "total": order.total})
        self.db.commit()
        self.ctx.defer(notify_order_placed, order.id)
        self.ctx.defer(check_low_stock, [l.variant.id for l in lines])
        return self.detail(self._get_scoped(order.id))

    # ------------------------------------------------------------ state machine
    def _transition(self, order: Order, new: str, note: str | None, *, internal: bool = False, data: OrderStatusUpdate | None = None) -> None:
        old = order.status
        if new not in TRANSITIONS.get(old, set()):
            raise BadRequest(f"Cannot change order from {old} to {new}", code="invalid_transition",
                             details={"allowed": sorted(TRANSITIONS.get(old, set()))})
        now = utcnow()
        if new == "CONFIRMED":
            if not internal and order.payment_status != "paid" and order.payment_method != "cod":
                raise BadRequest("The order has not been paid yet", code="order_unpaid")
            if order.stock_state == "reserved":
                self.inventory.commit_reserved(order)
        elif new == "CANCELLED":
            order.cancelled_at = now
            if order.stock_state == "reserved":
                self.inventory.release_reserved(order, note or "Order cancelled")
            elif order.stock_state == "committed":
                self.inventory.restock(order, "cancellation_restock", note or "Order cancelled")
            for usage in self.db.scalars(select(CouponUsage).where(CouponUsage.tenant_id == self.tenant_id, CouponUsage.order_id == order.id,
                                                                  CouponUsage.released_at.is_(None))):
                usage.released_at = now
        elif new == "SHIPPED":
            ship = order.shipment or Shipment(tenant_id=self.tenant_id)
            if data:
                ship.carrier = data.carrier or ship.carrier
                ship.tracking_number = data.tracking_number or ship.tracking_number
                ship.tracking_url = data.tracking_url or ship.tracking_url
            ship.status, ship.shipped_at = "in_transit", now
            if order.shipment is None:
                order.shipment = ship
        elif new == "DELIVERED":
            order.delivered_at = now
            if order.shipment:
                order.shipment.status, order.shipment.delivered_at = "delivered", now
            if order.payment_method == "cod" and order.payment_status == "unpaid":
                order.payment_status = "paid"  # cash collected on delivery
        elif new == "RETURNED":
            if order.stock_state == "committed":
                self.inventory.restock(order, "return_restock", note or "Order returned")
            if order.shipment:
                order.shipment.status = "returned"
        elif new == "REFUNDED" and not internal:
            raise BadRequest("Use the refund action to refund an order", code="use_refund_endpoint")
        order.status = new
        order.history.append(OrderStatusHistory(
            tenant_id=self.tenant_id, from_status=old, to_status=new, note=note, changed_by=self.ctx.user.id if self.ctx.user else None))

    def update_status(self, order_id: uuid.UUID, data: OrderStatusUpdate) -> OrderDetail:
        self.ctx.require(ORDERS_UPDATE)
        order = self._get_scoped(order_id, for_update=True)
        self._transition(order, data.status, data.note, data=data)
        self.audit("order.status_changed", "order", order.id, {"to": data.status, "note": data.note})
        self.db.commit()
        self.ctx.defer(notify_order_status, order.id, data.status)
        return self.detail(self._get_scoped(order.id))

    def customer_cancel(self, order_id: uuid.UUID, reason: str | None) -> OrderDetail:
        order = self._get_scoped(order_id, for_update=True)
        if order.status not in CUSTOMER_CANCELLABLE:
            raise BadRequest("This order can no longer be cancelled", code="not_cancellable")
        self._transition(order, "CANCELLED", reason or "Cancelled by customer", internal=True)
        self.audit("order.cancelled", "order", order.id, {"by": "customer"})
        self.db.commit()
        self.ctx.defer(notify_order_status, order.id, "CANCELLED")
        return self.detail(self._get_scoped(order.id))

    def request_return(self, order_id: uuid.UUID, reason: str) -> OrderDetail:
        order = self._get_scoped(order_id, for_update=True)
        if order.status != "DELIVERED":
            raise BadRequest("Only delivered orders can be returned", code="not_returnable")
        if order.delivered_at and as_aware(order.delivered_at) + timedelta(days=RETURN_WINDOW_DAYS) < utcnow():
            raise BadRequest(f"The {RETURN_WINDOW_DAYS}-day return window has passed", code="return_window_closed")
        order.return_reason = reason
        self._transition(order, "RETURN_REQUESTED", reason, internal=True)
        self.audit("order.return_requested", "order", order.id)
        self.db.commit()
        return self.detail(self._get_scoped(order.id))

    def assign(self, order_id: uuid.UUID, user_id: uuid.UUID | None) -> OrderDetail:
        self.ctx.require(ORDERS_ASSIGN)
        order = self._get_scoped(order_id)
        if user_id is not None:
            member = self.db.scalars(select(TenantMember).where(
                TenantMember.tenant_id == self.tenant_id, TenantMember.user_id == user_id, TenantMember.is_active.is_(True))).unique().first()
            if member is None:
                raise NotFound("Employee not found", code="employee_not_found")
        order.assigned_to_id = user_id
        self.audit("order.assigned", "order", order.id, {"user_id": user_id})
        self.db.commit()
        return self.detail(order)

    def tracking(self, order_id: uuid.UUID) -> dict:
        d = self.get(order_id)
        return {"order_number": d.order_number, "status": d.status, "shipment": d.shipment, "history": d.history}

    # ------------------------------------------------------------ called by payments / jobs
    def mark_paid(self, order: Order) -> None:
        order.payment_status = "paid"
        if order.status == "PENDING":
            self._transition(order, "CONFIRMED", "Payment received", internal=True)
            if self.ctx.tenant is not None:
                self.ctx.defer(notify_order_status, order.id, "CONFIRMED")

    def system_cancel(self, order: Order, reason: str) -> None:
        self._transition(order, "CANCELLED", reason, internal=True)
        self.audit("order.auto_cancelled", "order", order.id, {"reason": reason})
        self.db.flush()

