from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Iterable

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import selectinload

from app.models.category import Category
from app.models.inventory import Inventory, StockMovement
from app.models.product import Product, ProductVariant
from app.repositories.base import TenantRepository
from app.schemas.catalog import ProductFilters


class CategoryRepository(TenantRepository[Category]):
    model = Category
    label = "Category"

    def by_slug(self, slug: str) -> Category | None:
        return self.db.scalars(self.query().where(Category.slug == slug)).first()

    def slug_exists(self, slug: str, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(func.count()).select_from(Category).where(
            Category.tenant_id == self.tenant_id, Category.slug == slug
        )
        if exclude_id:
            stmt = stmt.where(Category.id != exclude_id)
        return bool(self.db.scalar(stmt))

    def descendant_ids(self, category_id: uuid.UUID) -> list[uuid.UUID]:
        ids = {category_id}
        frontier = {category_id}
        while frontier:
            children = self.db.scalars(
                select(Category.id).where(
                    Category.tenant_id == self.tenant_id, Category.parent_id.in_(frontier), Category.deleted_at.is_(None)
                )
            ).all()
            frontier = set(children) - ids
            ids |= frontier
        return list(ids)

    def product_counts(self, only_active: bool) -> dict[uuid.UUID, int]:
        stmt = (
            select(Product.category_id, func.count(Product.id))
            .where(Product.tenant_id == self.tenant_id, Product.deleted_at.is_(None), Product.category_id.is_not(None))
            .group_by(Product.category_id)
        )
        if only_active:
            stmt = stmt.where(Product.status == "active")
        return {cid: n for cid, n in self.db.execute(stmt).all()}


class ProductRepository(TenantRepository[Product]):
    model = Product
    label = "Product"

    def with_details(self) -> Select:
        return self.query().options(selectinload(Product.images), selectinload(Product.variants))

    def get_detail(self, product_id: uuid.UUID, *, for_update: bool = False) -> Product | None:
        return self.get(product_id, for_update=for_update, options=(selectinload(Product.images), selectinload(Product.variants)))

    def by_slug(self, slug: str) -> Product | None:
        return self.db.scalars(self.with_details().where(Product.slug == slug)).unique().first()

    def slug_exists(self, slug: str) -> bool:
        return bool(
            self.db.scalar(
                select(func.count()).select_from(Product).where(Product.tenant_id == self.tenant_id, Product.slug == slug)
            )
        )

    def product_sku_exists(self, sku: str, exclude_product_id: uuid.UUID | None = None) -> bool:
        stmt = select(func.count()).select_from(Product).where(Product.tenant_id == self.tenant_id, Product.sku == sku)
        if exclude_product_id:
            stmt = stmt.where(Product.id != exclude_product_id)
        return bool(self.db.scalar(stmt))

    def variant_sku_exists(self, sku: str, exclude_variant_id: uuid.UUID | None = None) -> bool:
        stmt = select(func.count()).select_from(ProductVariant).where(
            ProductVariant.tenant_id == self.tenant_id, ProductVariant.sku == sku
        )
        if exclude_variant_id:
            stmt = stmt.where(ProductVariant.id != exclude_variant_id)
        return bool(self.db.scalar(stmt))

    def filtered(self, f: ProductFilters, *, public: bool, category_ids: list[uuid.UUID] | None = None) -> Select:
        stmt = self.with_details()
        effective = Product.price * (Decimal(100) - Product.discount_percent) / Decimal(100)
        if public:
            stmt = stmt.where(Product.status == "active")
        elif f.status:
            stmt = stmt.where(Product.status == f.status)
        if f.q:
            like = f"%{f.q.strip().lower()}%"
            stmt = stmt.where(
                or_(func.lower(Product.name).like(like), func.lower(Product.sku).like(like), func.lower(Product.description).like(like))
            )
        if category_ids:
            stmt = stmt.where(Product.category_id.in_(category_ids))
        if f.min_price is not None:
            stmt = stmt.where(effective >= f.min_price)
        if f.max_price is not None:
            stmt = stmt.where(effective <= f.max_price)
        if f.featured is not None:
            stmt = stmt.where(Product.is_featured == f.featured)
        if f.in_stock is not None:
            stock = (
                select(func.coalesce(func.sum(Inventory.quantity_on_hand - Inventory.quantity_reserved), 0))
                .where(Inventory.product_id == Product.id, Inventory.tenant_id == self.tenant_id)
                .correlate(Product)
                .scalar_subquery()
            )
            stmt = stmt.where(stock > 0 if f.in_stock else stock <= 0)
        order = {
            "newest": Product.created_at.desc(),
            "oldest": Product.created_at.asc(),
            "price_asc": effective.asc(),
            "price_desc": effective.desc(),
            "name": func.lower(Product.name).asc(),
            "rating": Product.rating_avg.desc(),
        }[f.sort]
        return stmt.order_by(order, Product.id)


class InventoryRepository(TenantRepository[Inventory]):
    model = Inventory
    label = "Inventory record"

    def for_variants(self, variant_ids: Iterable[uuid.UUID], *, lock: bool = False) -> dict[uuid.UUID, Inventory]:
        ids = sorted(set(variant_ids), key=str)  # deterministic lock order prevents deadlocks
        if not ids:
            return {}
        stmt = self.query().where(Inventory.variant_id.in_(ids)).order_by(Inventory.variant_id)
        if lock:
            stmt = stmt.with_for_update()
        return {inv.variant_id: inv for inv in self.db.scalars(stmt).all()}

    def for_product(self, product_id: uuid.UUID, *, lock: bool = False) -> list[Inventory]:
        stmt = self.query().where(Inventory.product_id == product_id).order_by(Inventory.variant_id)
        if lock:
            stmt = stmt.with_for_update()
        return list(self.db.scalars(stmt).all())

    def stock_by_product(self, product_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, int]:
        ids = list(product_ids)
        if not ids:
            return {}
        stmt = (
            select(Inventory.product_id, func.sum(Inventory.quantity_on_hand - Inventory.quantity_reserved))
            .where(Inventory.tenant_id == self.tenant_id, Inventory.product_id.in_(ids))
            .group_by(Inventory.product_id)
        )
        return {pid: int(total or 0) for pid, total in self.db.execute(stmt).all()}

    def stock_by_variant(self, product_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, int]:
        ids = list(product_ids)
        if not ids:
            return {}
        stmt = select(Inventory.variant_id, Inventory.quantity_on_hand - Inventory.quantity_reserved).where(
            Inventory.tenant_id == self.tenant_id, Inventory.product_id.in_(ids)
        )
        return {vid: int(q) for vid, q in self.db.execute(stmt).all()}

    def listing(self, *, q: str | None, low_stock: bool | None) -> Select:
        stmt = (
            select(Inventory, Product.name, ProductVariant.name, ProductVariant.sku)
            .join(Product, Product.id == Inventory.product_id)
            .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
            .where(
                Inventory.tenant_id == self.tenant_id,
                Product.tenant_id == self.tenant_id,
                Product.deleted_at.is_(None),
                ProductVariant.deleted_at.is_(None),
            )
        )
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(Product.name).like(like), func.lower(ProductVariant.sku).like(like)))
        if low_stock:
            stmt = stmt.where(Inventory.quantity_on_hand - Inventory.quantity_reserved <= Inventory.low_stock_threshold)
        return stmt.order_by(Product.name, ProductVariant.name)

    def movements(self, product_id: uuid.UUID | None) -> Select:
        stmt = select(StockMovement).where(StockMovement.tenant_id == self.tenant_id)
        if product_id:
            stmt = stmt.where(StockMovement.product_id == product_id)
        return stmt.order_by(StockMovement.created_at.desc(), StockMovement.id)

