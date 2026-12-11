import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import (
    Base,
    JSONType,
    SoftDeleteMixin,
    TenantScoped,
    TimestampMixin,
    UUIDPrimaryKey,
)


class Tenant(UUIDPrimaryKey, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "tenants"
    __table_args__ = (
        CheckConstraint("status in ('pending','active','suspended')", name="status_valid"),
        CheckConstraint("tax_rate >= 0 and tax_rate <= 100", name="tax_rate_range"),
        CheckConstraint("shipping_flat_rate >= 0", name="shipping_nonneg"),
        CheckConstraint("slug = lower(slug)", name="slug_lowercase"),
    )

    name: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(63), unique=True, index=True)
    # Future-proofing: <slug>.platform.com resolves through `slug`; a vanity domain resolves through this column.
    custom_domain: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    shipping_flat_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    free_shipping_threshold: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    storefront: Mapped[dict] = mapped_column(JSONType, default=dict)
    payment_settings: Mapped[dict] = mapped_column(JSONType, default=dict)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)


role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", Uuid, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", Uuid, ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Permission(UUIDPrimaryKey, Base):
    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(64), unique=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)


class Role(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    permissions: Mapped[list[Permission]] = relationship(secondary=role_permissions, lazy="selectin")


class TenantMember(UUIDPrimaryKey, TenantScoped, TimestampMixin, Base):
    """Membership of a user in a tenant (owner or staff). ``extra_permissions`` grants per-employee extras."""

    __tablename__ = "tenant_members"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", name="uq_tenant_members_tenant_user"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("roles.id"))
    extra_permissions: Mapped[list] = mapped_column(JSONType, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    job_title: Mapped[str | None] = mapped_column(String(100), nullable=True)

    role: Mapped[Role] = relationship(lazy="joined")
    user = relationship("User", lazy="joined")


class PlatformSetting(Base):
    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONType, default=dict)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
