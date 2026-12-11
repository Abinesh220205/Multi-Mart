"""Tenant analytics and platform analytics. All tenant queries carry an explicit tenant_id predicate."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.core.database import as_aware, utcnow
from app.core.permissions import ANALYTICS_READ
from app.models.customer import Customer
from app.models.inventory import Inventory
from app.models.order import Order, OrderItem
from app.models.product import Product, ProductVariant
from app.models.subscription import Subscription, SubscriptionPayment
from app.models.tenant import Tenant
from app.core.tenant import unscoped
from app.services.base import BaseService
from app.services.pricing import q

REVENUE_STATUSES = ("CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED", "RETURN_REQUESTED")
ZERO = Decimal("0.00")


def _money(v) -> str:
    return f"{q(Decimal(str(v or 0))):.2f}"


class AnalyticsService(BaseService):
    def _revenue_orders(self):
        return (Order.tenant_id == self.tenant_id, Order.status.in_(REVENUE_STATUSES))

    def overview(self) -> dict:
        self.ctx.require(ANALYTICS_READ)
        t = self.tenant_id
        revenue, orders_ok = self.db.execute(select(func.coalesce(func.sum(Order.total), 0), func.count(Order.id)).where(*self._revenue_orders())).one()
        total_orders = self.db.scalar(select(func.count()).select_from(Order).where(Order.tenant_id == t)) or 0
        customers = self.db.scalar(select(func.count()).select_from(Customer).where(Customer.tenant_id == t, Customer.deleted_at.is_(None))) or 0
        products = self.db.scalar(select(func.count()).select_from(Product).where(Product.tenant_id == t, Product.deleted_at.is_(None))) or 0
        now = utcnow()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        month_rev = self.db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(*self._revenue_orders(), Order.placed_at >= month_start)) or 0
        today_orders = self.db.scalar(select(func.count()).select_from(Order).where(
            Order.tenant_id == t, Order.placed_at >= now.replace(hour=0, minute=0, second=0, microsecond=0))) or 0
        dist = self.db.execute(select(Order.status, func.count(Order.id)).where(Order.tenant_id == t).group_by(Order.status)).all()
        recent = self.db.scalars(select(Order).where(Order.tenant_id == t).order_by(Order.placed_at.desc()).limit(6)).unique().all()
        avg = (Decimal(str(revenue)) / orders_ok) if orders_ok else ZERO
        return {
            "total_revenue": _money(revenue), "total_orders": int(total_orders), "total_customers": int(customers),
            "total_products": int(products), "average_order_value": _money(avg), "revenue_this_month": _money(month_rev),
            "orders_today": int(today_orders), "status_distribution": {s: int(n) for s, n in dist},
            "recent_orders": [{"id": str(o.id), "order_number": o.order_number, "status": o.status, "total": _money(o.total),
                               "customer_name": o.customer.full_name, "placed_at": o.placed_at.isoformat()} for o in recent],
            "low_stock_products": self.low_stock(limit=6),
        }

    def sales(self, period: str, span: int) -> dict:
        self.ctx.require(ANALYTICS_READ)
        now = utcnow()
        if period == "monthly":
            start = (now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=31 * (span - 1))).replace(day=1)
            fmt, keys = "%Y-%m", []
            cursor = start
            for _ in range(span):
                keys.append(cursor.strftime(fmt))
                cursor = (cursor + timedelta(days=32)).replace(day=1)
        else:
            start = (now - timedelta(days=span - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
            fmt = "%Y-%m-%d"
            keys = [(start + timedelta(days=i)).strftime(fmt) for i in range(span)]
        rows = self.db.execute(select(Order.placed_at, Order.total).where(*self._revenue_orders(), Order.placed_at >= start)).all()
        revenue: dict[str, Decimal] = defaultdict(Decimal)
        count: dict[str, int] = defaultdict(int)
        for placed_at, total in rows:
            k = as_aware(placed_at).strftime(fmt)  # type: ignore[union-attr]
            revenue[k] += Decimal(str(total))
            count[k] += 1
        return {"period": period, "series": [{"label": k, "revenue": _money(revenue.get(k, 0)), "orders": count.get(k, 0)} for k in keys]}

    def best_sellers(self, limit: int = 10) -> list[dict]:
        self.ctx.require(ANALYTICS_READ)
        rows = self.db.execute(
            select(OrderItem.product_id, OrderItem.product_name, func.sum(OrderItem.quantity), func.sum(OrderItem.line_total))
            .join(Order, Order.id == OrderItem.order_id)
            .where(OrderItem.tenant_id == self.tenant_id, *self._revenue_orders())
            .group_by(OrderItem.product_id, OrderItem.product_name)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(limit)
        ).all()
        return [{"product_id": str(pid), "name": name, "units_sold": int(units), "revenue": _money(rev)} for pid, name, units, rev in rows]

    def low_stock(self, limit: int = 20) -> list[dict]:
        rows = self.db.execute(
            select(Inventory, Product.name, ProductVariant.name)
            .join(Product, Product.id == Inventory.product_id)
            .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
            .where(Inventory.tenant_id == self.tenant_id, Product.tenant_id == self.tenant_id, Product.deleted_at.is_(None),
                   ProductVariant.deleted_at.is_(None), Inventory.quantity_on_hand - Inventory.quantity_reserved <= Inventory.low_stock_threshold)
            .order_by((Inventory.quantity_on_hand - Inventory.quantity_reserved).asc()).limit(limit)
        ).all()
        return [{"product_id": str(i.product_id), "name": pn if vn == "Default" else f"{pn} - {vn}", "available": i.available,
                 "threshold": i.low_stock_threshold} for i, pn, vn in rows]

    def products(self) -> dict:
        return {"best_sellers": self.best_sellers(), "low_stock": self.low_stock()}


class PlatformAnalyticsService(BaseService):
    """Cross-tenant numbers for super admins (session is unscoped; queries aggregate explicitly)."""

    def overview(self) -> dict:
        db = self.db
        with unscoped(db):
            by_status = dict(db.execute(select(Tenant.status, func.count(Tenant.id)).where(Tenant.deleted_at.is_(None)).group_by(Tenant.status)).all())
            gmv, orders_ok = db.execute(select(func.coalesce(func.sum(Order.total), 0), func.count(Order.id)).where(Order.status.in_(REVENUE_STATUSES))).one()
            total_orders = db.scalar(select(func.count()).select_from(Order)) or 0
            customers = db.scalar(select(func.count()).select_from(Customer).where(Customer.deleted_at.is_(None))) or 0
            platform_rev = db.scalar(select(func.coalesce(func.sum(SubscriptionPayment.amount), 0)).where(SubscriptionPayment.status == "paid")) or 0
            pending_rev = db.scalar(select(func.coalesce(func.sum(SubscriptionPayment.amount), 0)).where(SubscriptionPayment.status == "pending")) or 0
            top = db.execute(
                select(Tenant.id, Tenant.name, func.coalesce(func.sum(Order.total), 0), func.count(Order.id))
                .join(Order, Order.tenant_id == Tenant.id).where(Order.status.in_(REVENUE_STATUSES))
                .group_by(Tenant.id, Tenant.name).order_by(func.sum(Order.total).desc()).limit(5)
            ).all()
            since = utcnow() - timedelta(days=365)
            paid = db.execute(select(SubscriptionPayment.paid_at, SubscriptionPayment.amount).where(
                SubscriptionPayment.status == "paid", SubscriptionPayment.paid_at >= since)).all()
            new_tenants = db.execute(select(Tenant.created_at).where(Tenant.created_at >= since)).all()
            plans = db.execute(select(Subscription.status, func.count(Subscription.id)).group_by(Subscription.status)).all()
        monthly: dict[str, Decimal] = defaultdict(Decimal)
        for paid_at, amount in paid:
            if paid_at:
                monthly[as_aware(paid_at).strftime("%Y-%m")] += Decimal(str(amount))  # type: ignore[union-attr]
        signups: dict[str, int] = defaultdict(int)
        for (created,) in new_tenants:
            signups[as_aware(created).strftime("%Y-%m")] += 1  # type: ignore[union-attr]
        months = sorted(set(monthly) | set(signups))
        return {
            "tenants_by_status": {k: int(v) for k, v in by_status.items()}, "total_tenants": int(sum(by_status.values())),
            "total_orders": int(total_orders), "total_customers": int(customers), "gross_merchandise_value": _money(gmv),
            "platform_revenue": _money(platform_rev), "pending_revenue": _money(pending_rev),
            "subscriptions_by_status": {k: int(v) for k, v in plans},
            "top_tenants": [{"id": str(i), "name": n, "revenue": _money(r), "orders": int(c)} for i, n, r, c in top],
            "monthly": [{"month": m, "subscription_revenue": _money(monthly.get(m, 0)), "new_tenants": signups.get(m, 0)} for m in months],
        }

