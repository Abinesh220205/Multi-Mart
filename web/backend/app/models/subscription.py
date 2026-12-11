import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKey


class SubscriptionPlan(UUIDPrimaryKey, TimestampMixin, Base):
    """Platform-level SaaS plans (not tenant data)."""

    __tablename__ = "subscription_plans"
    __table_args__ = (CheckConstraint("price_monthly >= 0 and price_yearly >= 0", name="prices_nonneg"),)

    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    price_monthly: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    price_yearly: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    max_products: Mapped[int] = mapped_column(Integer, default=100)
    max_staff: Mapped[int] = mapped_column(Integer, default=3)
    features: Mapped[list] = mapped_column(JSONType, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Subscription(UUIDPrimaryKey, TimestampMixin, Base):
    """A tenant's current plan. Platform data: tenants read their own row through explicit filters."""

    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("status in ('trialing','active','past_due','cancelled')", name="status_valid"),
        CheckConstraint("billing_cycle in ('monthly','yearly')", name="cycle_valid"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), unique=True, index=True
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("subscription_plans.id"))
    status: Mapped[str] = mapped_column(String(20), default="trialing")
    billing_cycle: Mapped[str] = mapped_column(String(10), default="monthly")
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    plan: Mapped[SubscriptionPlan] = relationship(lazy="joined")


class SubscriptionPayment(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "subscription_payments"
    __table_args__ = (
        CheckConstraint("status in ('pending','paid','failed','refunded')", name="status_valid"),
        CheckConstraint("amount >= 0", name="amount_nonneg"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    subscription_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("subscriptions.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
