"""Categories and products (with images, variants and stock)."""
from __future__ import annotations

import secrets
import uuid
from decimal import Decimal

from sqlalchemy import update

from app.core.database import utcnow
from app.core.errors import BadRequest, Conflict, NotFound
from app.core.permissions import PRODUCTS_READ
from app.core.security import slugify
from app.models.category import Category
from app.models.product import Product, ProductImage, ProductVariant
from app.repositories.catalog import CategoryRepository, InventoryRepository, ProductRepository
from app.schemas.catalog import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    ImageIn,
    ImageOut,
    ProductCreate,
    ProductFilters,
    ProductOut,
    ProductUpdate,
    VariantIn,
    VariantOut,
    VariantUpdate,
)
from app.schemas.common import PageParams
from app.services.base import BaseService
from app.services.inventory_service import InventoryService
from app.services.pricing import q, unit_price_for
from app.services.subscription_service import SubscriptionService
from app.utils.files import save_image


class CategoryService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        self.repo = CategoryRepository(self.db, self.tenant_id)

    def _unique_slug(self, name: str, exclude_id: uuid.UUID | None = None) -> str:
        base = slugify(name)
        slug, n = base, 2
        while self.repo.slug_exists(slug, exclude_id):
            slug, n = f"{base}-{n}", n + 1
        return slug

    def _check_parent(self, parent_id: uuid.UUID | None, self_id: uuid.UUID | None = None) -> None:
        if parent_id is None:
            return
        self.repo.get_or_404(parent_id)  # cross-tenant parent => 404
        if self_id and parent_id in self.repo.descendant_ids(self_id):
            raise BadRequest("A category cannot be its own ancestor", code="category_cycle")

    def list(self, public: bool) -> list[CategoryOut]:
        stmt = self.repo.query().order_by(Category.sort_order, Category.name)
        if public:
            stmt = stmt.where(Category.is_active.is_(True))
        counts = self.repo.product_counts(only_active=public)
        out = []
        for c in self.repo.list_all(stmt):
            item = CategoryOut.model_validate(c)
            item.product_count = counts.get(c.id, 0)
            out.append(item)
        return out

    def create(self, data: CategoryCreate) -> Category:
        self._check_parent(data.parent_id)
        cat = Category(**data.model_dump(), slug=self._unique_slug(data.name))
        self.repo.add(cat)
        self.db.flush()
        self.audit("category.created", "category", cat.id, {"name": cat.name})
        self.db.commit()
        return cat

    def update(self, category_id: uuid.UUID, data: CategoryUpdate) -> Category:
        cat = self.repo.get_or_404(category_id)
        values = data.model_dump(exclude_unset=True)
        if "parent_id" in values:
            self._check_parent(values["parent_id"], cat.id)
        if "name" in values and values["name"] and values["name"] != cat.name:
            cat.slug = self._unique_slug(values["name"], cat.id)
        for k, v in values.items():
            setattr(cat, k, v)
        self.audit("category.updated", "category", cat.id, values)
        self.db.commit()
        return cat

    def delete(self, category_id: uuid.UUID) -> None:
        cat = self.repo.get_or_404(category_id)
        self.db.execute(update(Product).where(Product.tenant_id == self.tenant_id, Product.category_id == cat.id).values(category_id=None))
        self.db.execute(update(Category).where(Category.tenant_id == self.tenant_id, Category.parent_id == cat.id).values(parent_id=None))
        cat.deleted_at = utcnow()
        cat.slug = f"{cat.slug}--deleted-{cat.id.hex[:8]}"
        cat.is_active = False
        self.audit("category.deleted", "category", cat.id)
        self.db.commit()


class ProductService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        self.repo = ProductRepository(self.db, self.tenant_id)
        self.inv = InventoryService(ctx, self.tenant_id)
        self.cats = CategoryRepository(self.db, self.tenant_id)

    @property
    def is_public_view(self) -> bool:
        return not (self.ctx.is_staff_side and self.ctx.has(PRODUCTS_READ))

    # ------------------------------------------------------------ serialisation
    def serialize(self, product: Product, stock_p: dict, stock_v: dict) -> ProductOut:
        variants = [
            VariantOut(
                id=v.id, name=v.name, sku=v.sku, attributes=v.attributes or {}, price_override=v.price_override,
                effective_price=unit_price_for(product, v), is_default=v.is_default, is_active=v.is_active,
                available_stock=max(stock_v.get(v.id, 0), 0),
            )
            for v in product.variants
        ]
        available = max(stock_p.get(product.id, 0), 0)
        return ProductOut(
            id=product.id, name=product.name, slug=product.slug, description=product.description, sku=product.sku,
            category_id=product.category_id, category_name=product.category.name if product.category else None,
            price=product.price, discount_percent=product.discount_percent, effective_price=unit_price_for(product, None),
            status=product.status, is_featured=product.is_featured, rating_avg=product.rating_avg or Decimal(0),
            rating_count=product.rating_count or 0, images=[ImageOut.model_validate(i) for i in product.images],
            variants=variants, available_stock=available, in_stock=available > 0, created_at=product.created_at,
        )

    def _serialize_many(self, products: list[Product]) -> list[ProductOut]:
        ids = [p.id for p in products]
        inv = InventoryRepository(self.db, self.tenant_id)
        sp, sv = inv.stock_by_product(ids), inv.stock_by_variant(ids)
        return [self.serialize(p, sp, sv) for p in products]

    def one(self, product: Product) -> ProductOut:
        return self._serialize_many([product])[0]

    # ------------------------------------------------------------ reads
    def list(self, f: ProductFilters, params: PageParams) -> tuple[list[ProductOut], int]:
        category_ids = None
        if f.category_id or f.category_slug:
            cat = self.cats.get(f.category_id) if f.category_id else self.cats.by_slug(f.category_slug)  # type: ignore[arg-type]
            category_ids = self.cats.descendant_ids(cat.id) if cat else [uuid.UUID(int=0)]
        stmt = self.repo.filtered(f, public=self.is_public_view, category_ids=category_ids)
        products, total = self.repo.paginate(stmt, params)
        return self._serialize_many(products), total

    def get(self, product_id: uuid.UUID) -> ProductOut:
        return self.one(self._get_visible(self.repo.get_detail(product_id)))

    def get_by_slug(self, slug: str) -> ProductOut:
        return self.one(self._get_visible(self.repo.by_slug(slug)))

    def _get_visible(self, product: Product | None) -> Product:
        if product is None or (self.is_public_view and product.status != "active"):
            raise NotFound("Product not found", code="product_not_found")
        return product

    # ------------------------------------------------------------ writes
    def _unique_slug(self, name: str) -> str:
        base = slugify(name, 80)
        slug, n = base, 2
        while self.repo.slug_exists(slug):
            slug, n = f"{base}-{n}", n + 1
        return slug

    def _gen_sku(self, name: str) -> str:
        while True:
            sku = f"{slugify(name, 12).upper()}-{secrets.token_hex(2).upper()}"
            if not self.repo.product_sku_exists(sku) and not self.repo.variant_sku_exists(sku):
                return sku

    def _check_category(self, category_id: uuid.UUID | None) -> None:
        if category_id:
            self.cats.get_or_404(category_id)

    def create(self, data: ProductCreate) -> ProductOut:
        SubscriptionService(self.ctx).enforce("products")
        self._check_category(data.category_id)
        sku = (data.sku or self._gen_sku(data.name)).strip().upper()
        if self.repo.product_sku_exists(sku) or self.repo.variant_sku_exists(sku):
            raise Conflict("SKU already in use", code="sku_taken")
        product = Product(
            name=data.name.strip(), slug=self._unique_slug(data.name), sku=sku, description=data.description,
            category_id=data.category_id, price=q(data.price), discount_percent=data.discount_percent,
            status=data.status, is_featured=data.is_featured,
        )
        self.repo.add(product)
        self.db.flush()
        for pos, img in enumerate(data.images):
            self.db.add(ProductImage(tenant_id=self.tenant_id, product_id=product.id, url=img.url, alt=img.alt or product.name,
                                     position=pos, is_primary=img.is_primary or pos == 0))
        variants = data.variants or [VariantIn(name="Default", stock=data.initial_stock)]
        seen: set[str] = set()
        for idx, v in enumerate(variants):
            vsku = (v.sku.strip().upper() if v.sku else (sku if not data.variants else f"{sku}-{idx + 1}"))
            if vsku in seen or (idx > 0 or data.variants) and self.repo.variant_sku_exists(vsku) and vsku != sku:
                raise Conflict(f"Variant SKU '{vsku}' already in use", code="sku_taken")
            seen.add(vsku)
            self._add_variant(product, v, vsku, is_default=idx == 0, threshold=data.low_stock_threshold)
        self.audit("product.created", "product", product.id, {"name": product.name, "sku": sku})
        self.db.commit()
        return self.get(product.id)

    def _add_variant(self, product: Product, v: VariantIn, sku: str, *, is_default: bool, threshold: int | None) -> ProductVariant:
        variant = ProductVariant(
            tenant_id=self.tenant_id, product_id=product.id, name=v.name, sku=sku, attributes=v.attributes,
            price_override=v.price_override, is_default=is_default, is_active=v.is_active,
        )
        self.db.add(variant)
        self.db.flush()
        self.inv.create_for_variant(product.id, variant.id, v.stock, threshold)
        return variant

    def update(self, product_id: uuid.UUID, data: ProductUpdate) -> ProductOut:
        product = self.repo.get_detail(product_id)
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        values = data.model_dump(exclude_unset=True)
        if values.pop("clear_category", False):
            product.category_id = None
        elif "category_id" in values and values["category_id"]:
            self._check_category(values["category_id"])
        elif "category_id" in values:
            values.pop("category_id")
        if values.get("sku"):
            sku = values["sku"].strip().upper()
            default_variant = next((v for v in product.variants if v.is_default), None)
            if self.repo.product_sku_exists(sku, product.id) or self.repo.variant_sku_exists(sku, default_variant.id if default_variant else None):
                raise Conflict("SKU already in use", code="sku_taken")
            values["sku"] = sku
            if default_variant and default_variant.sku == product.sku:
                default_variant.sku = sku
        if "price" in values and values["price"] is not None:
            values["price"] = q(values["price"])
        for k, v in values.items():
            if v is not None or k == "description":
                setattr(product, k, v)
        self.audit("product.updated", "product", product.id, values)
        self.db.commit()
        return self.get(product.id)

    def delete(self, product_id: uuid.UUID) -> None:
        product = self.repo.get_detail(product_id)
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        now, tag = utcnow(), product.id.hex[:8]
        for v in product.variants:
            v.deleted_at, v.sku, v.is_active = now, f"{v.sku}--del-{tag}", False
        product.deleted_at, product.status = now, "archived"
        product.slug, product.sku = f"{product.slug}--deleted-{tag}", f"{product.sku}--del-{tag}"
        self.audit("product.deleted", "product", product.id)
        self.db.commit()

    # ------------------------------------------------------------ images
    def add_image(self, product_id: uuid.UUID, *, url: str | None = None, content: bytes | None = None, alt: str | None = None) -> ProductOut:
        product = self.repo.get_detail(product_id)
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        if content is not None:
            url = save_image(self.tenant_id, content)
        if not url:
            raise BadRequest("An image is required", code="image_required")
        ImageIn(url=url)  # validates scheme
        self.db.add(ProductImage(tenant_id=self.tenant_id, product_id=product.id, url=url, alt=alt or product.name,
                                 position=len(product.images), is_primary=not product.images))
        self.audit("product.image_added", "product", product.id, {"url": url})
        self.db.commit()
        self.db.expire(product, ["images"])
        return self.get(product.id)

    def delete_image(self, product_id: uuid.UUID, image_id: uuid.UUID) -> ProductOut:
        product = self.repo.get_detail(product_id)
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        image = next((i for i in product.images if i.id == image_id), None)
        if image is None:
            raise NotFound("Image not found", code="image_not_found")
        was_primary = image.is_primary
        self.db.delete(image)
        self.db.flush()
        rest = [i for i in product.images if i.id != image_id]
        if was_primary and rest:
            rest[0].is_primary = True
        self.audit("product.image_deleted", "product", product.id, {"image_id": image_id})
        self.db.commit()
        self.db.expire(product, ["images"])
        return self.get(product.id)

    # ------------------------------------------------------------ variants
    def add_variant(self, product_id: uuid.UUID, data: VariantIn) -> ProductOut:
        product = self.repo.get_detail(product_id)
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        sku = (data.sku or f"{product.sku}-{secrets.token_hex(2)}").strip().upper()
        if self.repo.variant_sku_exists(sku):
            raise Conflict("SKU already in use", code="sku_taken")
        self._add_variant(product, data, sku, is_default=False, threshold=None)
        self.audit("variant.created", "product", product.id, {"sku": sku})
        self.db.commit()
        self.db.expire(product, ["variants"])
        return self.get(product.id)

    def update_variant(self, product_id: uuid.UUID, variant_id: uuid.UUID, data: VariantUpdate) -> ProductOut:
        product = self.repo.get_detail(product_id)
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        variant = next((v for v in product.variants if v.id == variant_id), None)
        if variant is None:
            raise NotFound("Variant not found", code="variant_not_found")
        values = data.model_dump(exclude_unset=True)
        if values.pop("clear_price_override", False):
            variant.price_override = None
        if values.get("sku"):
            sku = values["sku"].strip().upper()
            if self.repo.variant_sku_exists(sku, variant.id):
                raise Conflict("SKU already in use", code="sku_taken")
            values["sku"] = sku
        for k, v in values.items():
            if v is not None:
                setattr(variant, k, v)
        self.audit("variant.updated", "product", product.id, {"variant_id": variant_id})
        self.db.commit()
        self.db.expire(product, ["variants"])
        return self.get(product.id)

    def delete_variant(self, product_id: uuid.UUID, variant_id: uuid.UUID) -> ProductOut:
        product = self.repo.get_detail(product_id)
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        variant = next((v for v in product.variants if v.id == variant_id), None)
        if variant is None:
            raise NotFound("Variant not found", code="variant_not_found")
        if len(product.variants) <= 1:
            raise BadRequest("A product needs at least one variant", code="last_variant")
        variant.deleted_at, variant.is_active = utcnow(), False
        variant.sku = f"{variant.sku}--del-{variant.id.hex[:8]}"
        if variant.is_default:
            variant.is_default = False
            other = next(v for v in product.variants if v.id != variant_id)
            other.is_default = True
        self.audit("variant.deleted", "product", product.id, {"variant_id": variant_id})
        self.db.commit()
        self.db.expire(product, ["variants"])
        return self.get(product.id)

