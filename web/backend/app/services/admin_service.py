"""Super-admin operations: tenants, plans, subscription payments, platform users and settings.

The admin session is *unscoped*; every query here therefore filters explicitly and never touches tenant business
rows except for aggregate counts.
"""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select

from app.core.database import utcnow
from app.core.errors import BadRequest, Conflict, NotFound
from app.core.security import hash_password, validate_password_strength
from app.models.customer import Customer
from app.models.order import Order
from app.models.product import Product
from app.models.subscription import Subscription, SubscriptionPayment, SubscriptionPlan
from app.models.tenant import PlatformSetting, Tenant
from app.models.user import RefreshToken, User
from app.schemas.common import PageParams
from app.schemas.platform import (
    AdminTenantOut,
    AdminUserCreate,
    AdminUserUpdate,
    PlanCreate,
    PlanUpdate,
    SubscriptionPaymentUpdate,
    TenantStatusUpdate,
)
from app.services.analytics_service import REVENUE_STATUSES
from app.services.base import BaseService
from app.services.pricing import q

ALLOWED_SETTINGS = {"platform_name", "support_email", "default_currency", "maintenance_mode", "allow_signups", "trial_days"}


class AdminService(BaseService):
    # ------------------------------------------------------------ tenants
    def _tenant_row(self, t: Tenant) -> AdminTenantOut:
        db = self.db
        sub = db.scalars(select(Subscription).where(Subscription.tenant_id == t.id)).first()
        products = db.scalar(select(func.count()).select_from(Product).where(Product.tenant_id == t.id, Product.deleted_at.is_(None))) or 0
        orders = db.scalar(select(func.count()).select_from(Order).where(Order.tenant_id == t.id)) or 0
        customers = db.scalar(select(func.count()).select_from(Customer).where(Customer.tenant_id == t.id, Customer.deleted_at.is_(None))) or 0
        revenue = db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(Order.tenant_id == t.id, Order.status.in_(REVENUE_STATUSES))) or 0
        return AdminTenantOut(
            id=t.id, name=t.name, slug=t.slug, status=t.status, email=t.email, plan_code=sub.plan.code if sub else None,
            subscription_status=sub.status if sub else None, product_count=int(products), order_count=int(orders),
            customer_count=int(customers), revenue=q(Decimal(str(revenue))), created_at=t.created_at,
        )

    def list_tenants(self, q_: str | None, status: str | None, params: PageParams) -> tuple[list[AdminTenantOut], int]:
        stmt = select(Tenant).where(Tenant.deleted_at.is_(None))
        if q_:
            like = f"%{q_.lower()}%"
            stmt = stmt.where(or_(func.lower(Tenant.name).like(like), func.lower(Tenant.slug).like(like)))
        if status:
            stmt = stmt.where(Tenant.status == status)
        stmt = stmt.order_by(Tenant.created_at.desc(), Tenant.id)
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.scalars(stmt.limit(params.page_size).offset(params.offset)).all()
        return [self._tenant_row(t) for t in rows], int(total)

    def get_tenant(self, tenant_id: uuid.UUID) -> AdminTenantOut:
        return self._tenant_row(self._tenant(tenant_id))

    def _tenant(self, tenant_id: uuid.UUID) -> Tenant:
        t = self.db.scalars(select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))).first()
        if t is None:
            raise NotFound("Tenant not found", code="tenant_not_found")
        return t

    def set_tenant_status(self, tenant_id: uuid.UUID, data: TenantStatusUpdate) -> AdminTenantOut:
        t = self._tenant(tenant_id)
        old = t.status
        t.status = data.status
        if data.status == "active":
            t.suspended_reason = None
            t.approved_at = t.approved_at or utcnow()
        else:
            t.suspended_reason = data.reason
        self.audit("tenant.status_changed", "tenant", t.id, {"from": old, "to": data.status, "reason": data.reason}, tenant_id=t.id)
        self.db.commit()
        return self._tenant_row(t)

    # ------------------------------------------------------------ plans
    def list_plans(self) -> list[SubscriptionPlan]:
        return list(self.db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.price_monthly)).all())

    def create_plan(self, data: PlanCreate) -> SubscriptionPlan:
        if self.db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.code == data.code)).first():
            raise Conflict("A plan with this code already exists", code="plan_code_taken")
        plan = SubscriptionPlan(**data.model_dump())
        self.db.add(plan)
        self.audit("plan.created", "plan", None, {"code": data.code}, tenant_id=None)
        self.db.commit()
        return plan

    def update_plan(self, plan_id: uuid.UUID, data: PlanUpdate) -> SubscriptionPlan:
        plan = self.db.get(SubscriptionPlan, plan_id)
        if plan is None:
            raise NotFound("Plan not found", code="plan_not_found")
        for k, v in data.model_dump(exclude_unset=True).items():
            setattr(plan, k, v)
        self.audit("plan.updated", "plan", plan.id, data.model_dump(exclude_unset=True, mode="json"), tenant_id=None)
        self.db.commit()
        return plan

    # ------------------------------------------------------------ subscriptions & payments
    def list_subscriptions(self, params: PageParams, status: str | None):
        stmt = select(Subscription, Tenant.name).join(Tenant, Tenant.id == Subscription.tenant_id)
        if status:
            stmt = stmt.where(Subscription.status == status)
        stmt = stmt.order_by(Subscription.created_at.desc())
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.execute(stmt.limit(params.page_size).offset(params.offset)).all()
        return rows, int(total)

    def list_payments(self, params: PageParams, status: str | None):
        stmt = select(SubscriptionPayment, Tenant.name).join(Tenant, Tenant.id == SubscriptionPayment.tenant_id)
        if status:
            stmt = stmt.where(SubscriptionPayment.status == status)
        stmt = stmt.order_by(SubscriptionPayment.created_at.desc())
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.execute(stmt.limit(params.page_size).offset(params.offset)).all()
        return rows, int(total)

    def update_payment(self, payment_id: uuid.UUID, data: SubscriptionPaymentUpdate) -> SubscriptionPayment:
        pay = self.db.get(SubscriptionPayment, payment_id)
        if pay is None:
            raise NotFound("Payment not found", code="payment_not_found")
        if pay.status == "refunded":
            raise BadRequest("Refunded payments cannot be changed", code="payment_final")
        pay.status = data.status
        if data.reference:
            pay.reference = data.reference
        sub = self.db.get(Subscription, pay.subscription_id)
        if data.status == "paid":
            pay.paid_at = utcnow()
            if sub and sub.status in ("past_due", "trialing"):
                sub.status = "active"
        elif data.status == "failed" and sub:
            sub.status = "past_due"
        self.audit("subscription_payment.updated", "subscription_payment", pay.id, {"status": data.status}, tenant_id=pay.tenant_id)
        self.db.commit()
        return pay

    # ------------------------------------------------------------ users
    def list_users(self, q_: str | None, account_type: str | None, params: PageParams) -> tuple[list[User], int]:
        stmt = select(User).where(User.deleted_at.is_(None))
        if q_:
            like = f"%{q_.lower()}%"
            stmt = stmt.where(or_(func.lower(User.email).like(like), func.lower(User.full_name).like(like)))
        if account_type:
            stmt = stmt.where(User.account_type == account_type)
        stmt = stmt.order_by(User.created_at.desc(), User.id)
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        return list(self.db.scalars(stmt.limit(params.page_size).offset(params.offset)).all()), int(total)

    def create_admin(self, data: AdminUserCreate) -> User:
        validate_password_strength(data.password)
        if self.db.scalars(select(User).where(User.email == data.email.lower())).first():
            raise Conflict("A user with this email already exists", code="email_taken")
        user = User(email=data.email.lower(), password_hash=hash_password(data.password), full_name=data.full_name,
                    account_type="super_admin", email_verified=True)
        self.db.add(user)
        self.db.flush()
        self.audit("admin.created", "user", user.id, tenant_id=None)
        self.db.commit()
        return user

    def update_user(self, user_id: uuid.UUID, data: AdminUserUpdate) -> User:
        user = self.db.scalars(select(User).where(User.id == user_id, User.deleted_at.is_(None))).first()
        if user is None:
            raise NotFound("User not found", code="user_not_found")
        if self.ctx.user and user.id == self.ctx.user.id and data.is_active is False:
            raise BadRequest("You cannot suspend your own account", code="self_suspend")
        values = data.model_dump(exclude_unset=True)
        for k, v in values.items():
            setattr(user, k, v)
        if values.get("is_active") is False:  # kill every session of a suspended user
            for rt in self.db.scalars(select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))):
                rt.revoked_at = utcnow()
        self.audit("user.updated", "user", user.id, values, tenant_id=None)
        self.db.commit()
        return user

    # ------------------------------------------------------------ settings
    def get_settings(self) -> dict:
        return {s.key: s.value.get("value") for s in self.db.scalars(select(PlatformSetting)).all()}

    def update_settings(self, values: dict) -> dict:
        unknown = set(values) - ALLOWED_SETTINGS
        if unknown:
            raise BadRequest(f"Unknown settings: {', '.join(sorted(unknown))}", code="unknown_settings")
        for key, value in values.items():
            row = self.db.get(PlatformSetting, key)
            if row is None:
                self.db.add(PlatformSetting(key=key, value={"value": value}, updated_at=utcnow()))
            else:
                row.value, row.updated_at = {"value": value}, utcnow()
        self.audit("platform.settings_updated", "settings", None, values, tenant_id=None)
        self.db.commit()
        return self.get_settings()
