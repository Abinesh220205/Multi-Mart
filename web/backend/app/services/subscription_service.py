"""SaaS plans, tenant subscriptions and plan-limit enforcement."""
from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import utcnow
from app.core.errors import BadRequest, NotFound, PaymentRequired
from app.core.tenant import unscoped
from app.models.product import Product
from app.models.subscription import Subscription, SubscriptionPayment, SubscriptionPlan
from app.models.tenant import Tenant, TenantMember
from app.schemas.platform import PlanOut, SubscribeRequest, SubscriptionOut
from app.services.base import BaseService

DEFAULT_PLANS = [
    dict(code="starter", name="Starter", description="For new stores", price_monthly=Decimal("0"), price_yearly=Decimal("0"),
         max_products=50, max_staff=2, features=["Storefront", "Basic analytics", "Email support"]),
    dict(code="growth", name="Growth", description="For growing businesses", price_monthly=Decimal("999"),
         price_yearly=Decimal("9990"), max_products=1000, max_staff=10, features=["Everything in Starter", "Coupons", "Advanced analytics"]),
    dict(code="pro", name="Pro", description="For high volume stores", price_monthly=Decimal("2999"),
         price_yearly=Decimal("29990"), max_products=100000, max_staff=100, features=["Everything in Growth", "Priority support", "Custom domain"]),
]


def ensure_default_plans(db: Session) -> None:
    with unscoped(db):
        if db.scalar(select(func.count()).select_from(SubscriptionPlan)):
            return
        for plan in DEFAULT_PLANS:
            db.add(SubscriptionPlan(**plan))
        db.commit()


def start_trial(db: Session, tenant: Tenant) -> Subscription:
    plan = db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.code == settings.DEFAULT_PLAN_CODE)).first()
    if plan is None:
        plan = db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.is_active.is_(True)).order_by(SubscriptionPlan.price_monthly)).first()
    if plan is None:
        raise BadRequest("No subscription plans are configured", code="no_plans")
    now = utcnow()
    sub = Subscription(
        tenant_id=tenant.id,
        plan_id=plan.id,
        status="trialing",
        billing_cycle="monthly",
        current_period_start=now,
        current_period_end=now + timedelta(days=settings.TRIAL_DAYS),
        trial_ends_at=now + timedelta(days=settings.TRIAL_DAYS),
    )
    db.add(sub)
    return sub


class SubscriptionService(BaseService):
    def get_subscription(self, tenant_id: uuid.UUID | None = None) -> Subscription | None:
        tid = tenant_id or self.tenant_id
        with unscoped(self.db):
            return self.db.scalars(select(Subscription).where(Subscription.tenant_id == tid)).first()

    def usage(self, tenant_id: uuid.UUID) -> tuple[int, int]:
        products = self.db.scalar(
            select(func.count()).select_from(Product).where(Product.tenant_id == tenant_id, Product.deleted_at.is_(None))
        ) or 0
        staff = self.db.scalar(
            select(func.count()).select_from(TenantMember).where(
                TenantMember.tenant_id == tenant_id, TenantMember.is_active.is_(True)
            )
        ) or 0
        return int(products), max(0, int(staff) - 1)  # the owner does not count as staff

    def enforce(self, resource: str) -> None:
        sub = self.get_subscription()
        if sub is None or sub.status == "cancelled":
            raise PaymentRequired("No active subscription. Please choose a plan.", code="subscription_required")
        products, staff = self.usage(self.tenant_id)
        if resource == "products" and products >= sub.plan.max_products:
            raise PaymentRequired(f"Your {sub.plan.name} plan allows {sub.plan.max_products} products. Upgrade to add more.")
        if resource == "staff" and staff >= sub.plan.max_staff:
            raise PaymentRequired(f"Your {sub.plan.name} plan allows {sub.plan.max_staff} employees. Upgrade to add more.")

    def to_out(self, sub: Subscription, tenant_name: str | None = None, with_usage: bool = False) -> SubscriptionOut:
        products = staff = None
        if with_usage:
            products, staff = self.usage(sub.tenant_id)
        return SubscriptionOut(
            id=sub.id,
            tenant_id=sub.tenant_id,
            tenant_name=tenant_name,
            plan=PlanOut.model_validate(sub.plan),
            status=sub.status,
            billing_cycle=sub.billing_cycle,
            current_period_end=sub.current_period_end,
            trial_ends_at=sub.trial_ends_at,
            products_used=products,
            staff_used=staff,
        )

    def subscribe(self, data: SubscribeRequest) -> tuple[Subscription, SubscriptionPayment | None]:
        with unscoped(self.db):
            plan = self.db.scalars(
                select(SubscriptionPlan).where(SubscriptionPlan.code == data.plan_code, SubscriptionPlan.is_active.is_(True))
            ).first()
        if plan is None:
            raise NotFound("Plan not found", code="plan_not_found")
        sub = self.get_subscription()
        if sub is None:
            raise NotFound("Subscription not found")
        products, staff = self.usage(self.tenant_id)
        if products > plan.max_products or staff > plan.max_staff:
            raise BadRequest("Your current usage exceeds this plan's limits", code="plan_downgrade_blocked")
        amount = plan.price_yearly if data.billing_cycle == "yearly" else plan.price_monthly
        now = utcnow()
        sub.plan_id = plan.id
        sub.plan = plan
        sub.billing_cycle = data.billing_cycle
        sub.trial_ends_at = None
        sub.current_period_start = now
        sub.current_period_end = now + timedelta(days=365 if data.billing_cycle == "yearly" else 30)
        payment = None
        if amount > 0:
            # Charged offline / by the platform admin: stays pending until marked paid.
            sub.status = "past_due"
            payment = SubscriptionPayment(
                tenant_id=self.tenant_id, subscription_id=sub.id, amount=amount, status="pending", reference=f"INV-{now:%Y%m%d%H%M%S}"
            )
            self.db.add(payment)
        else:
            sub.status = "active"
        self.audit("subscription.changed", "subscription", sub.id, {"plan": plan.code, "cycle": data.billing_cycle})
        self.db.commit()
        return sub, payment
