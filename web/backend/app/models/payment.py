import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType, TenantScoped, TimestampMixin, UUIDPrimaryKey


class Payment(UUIDPrimaryKey, TenantScoped, TimestampMixin, Base):
    """One gateway attempt for an order. Card data is never stored - only gateway references."""

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "provider_order_id", name="uq_payments_tenant_provider_order"),
        UniqueConstraint("tenant_id", "provider_payment_id", name="uq_payments_tenant_provider_payment"),
        CheckConstraint("status in ('created','captured','failed','partially_refunded','refunded')", name="status_valid"),
        CheckConstraint("amount >= 0 and refunded_amount >= 0 and refunded_amount <= amount", name="amounts_valid"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="RESTRICT"), index=True)
    provider: Mapped[str] = mapped_column(String(20), default="razorpay")  # razorpay | mock
    provider_order_id: Mapped[str] = mapped_column(String(80))
    provider_payment_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[str] = mapped_column(String(24), default="created")
    signature_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    refund_reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WebhookEvent(UUIDPrimaryKey, TenantScoped, TimestampMixin, Base):
    """Processed gateway webhooks; the unique key provides idempotency for redelivered events."""

    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("tenant_id", "event_id", name="uq_webhook_events_tenant_event"),)

    event_id: Mapped[str] = mapped_column(String(100))
    event_type: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSONType, default=dict)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
