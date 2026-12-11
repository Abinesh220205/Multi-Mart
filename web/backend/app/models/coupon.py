import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, SoftDeleteMixin, TenantScoped, TimestampMixin, UUIDPrimaryKey


class Coupon(UUIDPrimaryKey, TenantScoped, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "coupons"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_coupons_tenant_code"),
        CheckConstraint("discount_type in ('percentage','fixed')", name="type_valid"),
        CheckConstraint("value > 0", name="value_positive"),
        CheckConstraint("discount_type <> 'percentage' or value <= 100", name="percentage_range"),
        CheckConstraint("min_order_value >= 0", name="min_order_nonneg"),
    )

    code: Mapped[str] = mapped_column(String(40))
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    discount_type: Mapped[str] = mapped_column(String(12))
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    min_order_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    max_discount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    usage_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    per_customer_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=True
    )  # customer-specific coupon
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    products: Mapped[list["CouponProduct"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class CouponProduct(UUIDPrimaryKey, TenantScoped, Base):
    """Restricts a coupon to specific products (no rows => applies to the whole cart)."""

    __tablename__ = "coupon_products"
    __table_args__ = (UniqueConstraint("coupon_id", "product_id", name="uq_coupon_products_coupon_product"),)

    coupon_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("coupons.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id", ondelete="CASCADE"))


class CouponUsage(UUIDPrimaryKey, TenantScoped, TimestampMixin, Base):
    __tablename__ = "coupon_usages"

    coupon_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("coupons.id", ondelete="CASCADE"), index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id", ondelete="CASCADE"), unique=True)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
