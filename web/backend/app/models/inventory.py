import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantScoped, TimestampMixin, UUIDPrimaryKey


class Inventory(UUIDPrimaryKey, TenantScoped, TimestampMixin, Base):
    """Stock level per variant. ``available = on_hand - reserved``; DB CHECKs make overselling impossible."""

    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("tenant_id", "variant_id", name="uq_inventory_tenant_variant"),
        CheckConstraint("quantity_on_hand >= 0", name="on_hand_nonneg"),
        CheckConstraint("quantity_reserved >= 0", name="reserved_nonneg"),
        CheckConstraint("quantity_reserved <= quantity_on_hand", name="reserved_lte_on_hand"),
        CheckConstraint("low_stock_threshold >= 0", name="threshold_nonneg"),
        Index("ix_inventory_tenant_product", "tenant_id", "product_id"),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id", ondelete="CASCADE"))
    variant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("product_variants.id", ondelete="CASCADE"))
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0)
    quantity_reserved: Mapped[int] = mapped_column(Integer, default=0)
    low_stock_threshold: Mapped[int] = mapped_column(Integer, default=5)

    @property
    def available(self) -> int:
        return self.quantity_on_hand - self.quantity_reserved

    @property
    def is_low(self) -> bool:
        return self.available <= self.low_stock_threshold


class StockMovement(UUIDPrimaryKey, TenantScoped, TimestampMixin, Base):
    """Append-only ledger of every stock change."""

    __tablename__ = "stock_movements"
    __table_args__ = (Index("ix_stock_movements_tenant_product", "tenant_id", "product_id", "created_at"),)

    inventory_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("inventory.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id", ondelete="CASCADE"))
    variant_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("product_variants.id", ondelete="CASCADE"))
    movement_type: Mapped[str] = mapped_column(String(30))
    quantity_change: Mapped[int] = mapped_column(Integer, default=0)  # delta of on_hand
    reserved_change: Mapped[int] = mapped_column(Integer, default=0)  # delta of reserved
    on_hand_after: Mapped[int] = mapped_column(Integer)
    reserved_after: Mapped[int] = mapped_column(Integer)
    reference_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
