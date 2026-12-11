"""Tenant-scoped background jobs. Signature: fn(db, tenant_id, *args) - see tasks/context.py."""
from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.models.inventory import Inventory
from app.models.notification import Notification
from app.models.order import Order
from app.models.product import Product, ProductVariant
from app.models.tenant import TenantMember
from app.services.email_service import send_email

logger = logging.getLogger(__name__)


def _team_user_ids(db: Session, tenant_id: uuid.UUID, *, owners_only: bool = False) -> list[uuid.UUID]:
    members = db.scalars(select(TenantMember).where(TenantMember.tenant_id == tenant_id, TenantMember.is_active.is_(True))).unique().all()
    return [m.user_id for m in members if not owners_only or m.role.name == "owner"]


def notify_order_placed(db: Session, tenant_id: uuid.UUID, order_id: uuid.UUID) -> None:
    order = db.scalars(select(Order).where(Order.tenant_id == tenant_id, Order.id == order_id)).unique().first()
    if order is None:
        return
    for user_id in _team_user_ids(db, tenant_id, owners_only=True):
        db.add(
            Notification(
                tenant_id=tenant_id,
                user_id=user_id,
                type="order.placed",
                title=f"New order {order.order_number}",
                message=f"{order.customer.full_name} placed an order worth {order.currency} {order.total}",
                data={"order_id": str(order.id)},
            )
        )
    db.add(
        Notification(
            tenant_id=tenant_id,
            user_id=order.customer.user_id,
            type="order.placed",
            title=f"Order {order.order_number} received",
            message="Thanks for your order! We'll keep you posted.",
            data={"order_id": str(order.id)},
        )
    )
    send_email(order.customer.email, f"Order {order.order_number} received", f"Thanks! Your order total is {order.total}.")


def notify_order_status(db: Session, tenant_id: uuid.UUID, order_id: uuid.UUID, status: str) -> None:
    order = db.scalars(select(Order).where(Order.tenant_id == tenant_id, Order.id == order_id)).unique().first()
    if order is None:
        return
    db.add(
        Notification(
            tenant_id=tenant_id,
            user_id=order.customer.user_id,
            type="order.status",
            title=f"Order {order.order_number} is now {status.replace('_', ' ').title()}",
            message=None,
            data={"order_id": str(order.id), "status": status},
        )
    )
    send_email(order.customer.email, f"Order {order.order_number}: {status}", f"Your order status changed to {status}.")


def check_low_stock(db: Session, tenant_id: uuid.UUID, variant_ids: list[uuid.UUID]) -> None:
    rows = db.execute(
        select(Inventory, Product.name, ProductVariant.name)
        .join(Product, Product.id == Inventory.product_id)
        .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
        .where(Inventory.tenant_id == tenant_id, Inventory.variant_id.in_(variant_ids))
    ).all()
    low = [(inv, pname, vname) for inv, pname, vname in rows if inv.is_low]
    if not low:
        return
    recipients = _team_user_ids(db, tenant_id)
    for inv, pname, vname in low:
        for user_id in recipients:
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    type="inventory.low",
                    title=f"Low stock: {pname} ({vname})",
                    message=f"Only {inv.available} left (threshold {inv.low_stock_threshold}).",
                    data={"product_id": str(inv.product_id), "variant_id": str(inv.variant_id)},
                )
            )


def expire_pending_orders(db: Session, tenant_id: uuid.UUID) -> int:
    """Cancel unpaid online orders whose payment window elapsed and release their reserved stock."""
    from app.core.tenant import RequestContext
    from app.services.order_service import OrderService

    now = utcnow()
    stale = db.scalars(
        select(Order).where(
            Order.tenant_id == tenant_id,
            Order.status == "PENDING",
            Order.payment_status.in_(("unpaid", "failed")),
            Order.expires_at.is_not(None),
            Order.expires_at < now - timedelta(seconds=0),
        )
    ).unique().all()
    if not stale:
        return 0
    ctx = RequestContext(db=db, role="system")
    service = OrderService(ctx, tenant_id=tenant_id)
    for order in stale:
        service.system_cancel(order, "Payment window expired")
    return len(stale)
