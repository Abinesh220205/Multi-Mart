"""Shopping cart: stock-aware item management and live server-side totals."""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.errors import BadRequest, Conflict, NotFound
from app.models.order import Cart, CartItem
from app.models.product import Product, ProductVariant
from app.repositories.sales import CartRepository
from app.repositories.catalog import InventoryRepository
from app.schemas.commerce import CartItemAdd, CartLineOut, CartOut
from app.services.base import BaseService
from app.services.coupon_service import CouponInvalid, CouponService
from app.services.pricing import PricedLine, Totals, compute_totals, price_line, q


class CartService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        assert ctx.customer is not None, "cart requires a customer"
        self.customer = ctx.customer
        self.repo = CartRepository(self.db, self.tenant_id)
        self.inv = InventoryRepository(self.db, self.tenant_id)

    # ------------------------------------------------------------ helpers
    def _variant_with_product(self, variant_id: uuid.UUID) -> tuple[ProductVariant, Product] | None:
        row = self.db.execute(
            select(ProductVariant, Product)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(
                ProductVariant.tenant_id == self.tenant_id,
                Product.tenant_id == self.tenant_id,
                ProductVariant.id == variant_id,
                ProductVariant.deleted_at.is_(None),
                Product.deleted_at.is_(None),
            )
            .options(selectinload(Product.images))
        ).first()
        return (row[0], row[1]) if row else None

    def _unavailable_reason(self, variant: ProductVariant, product: Product, available: int, qty: int) -> str | None:
        if product.status != "active" or not variant.is_active:
            return "No longer available"
        if available <= 0:
            return "Out of stock"
        if qty > available:
            return f"Only {available} left"
        return None

    # ------------------------------------------------------------ priced lines (shared with checkout)
    def priced_lines(self, cart: Cart) -> tuple[list[PricedLine], dict[uuid.UUID, str | None], dict[uuid.UUID, int]]:
        """Returns lines for purchasable items, a variant_id->issue map and available stock per variant."""
        lines: list[PricedLine] = []
        issues: dict[uuid.UUID, str | None] = {}
        stock: dict[uuid.UUID, int] = {}
        inv_rows = self.inv.for_variants([i.variant_id for i in cart.items])
        for item in cart.items:
            pair = self._variant_with_product(item.variant_id)
            if pair is None:
                issues[item.variant_id] = "No longer available"
                continue
            variant, product = pair
            inv = inv_rows.get(variant.id)
            available = max(inv.available, 0) if inv else 0
            stock[variant.id] = available
            issue = self._unavailable_reason(variant, product, available, item.quantity)
            issues[variant.id] = issue
            lines.append(price_line(product, variant, item.quantity))
        return lines, issues, stock

    def totals(self, cart: Cart, lines: list[PricedLine]) -> tuple[Totals, str | None]:
        discount, coupon, error = Decimal("0"), None, None
        if cart.coupon_code and lines:
            try:
                coupon, discount = CouponService(self.ctx, self.tenant_id).evaluate(cart.coupon_code, self.customer.id, lines)
            except CouponInvalid as exc:
                error = exc.message
        return compute_totals(self.ctx.tenant, lines, discount, coupon), error  # type: ignore[arg-type]

    # ------------------------------------------------------------ view
    def view(self) -> CartOut:
        cart = self.repo.for_customer(self.customer.id)
        tenant = self.ctx.tenant
        assert tenant is not None
        if cart is None or not cart.items:
            return CartOut(id=cart.id if cart else None, items=[], item_count=0, subtotal=q(Decimal(0)), discount=q(Decimal(0)),
                           tax=q(Decimal(0)), shipping=q(Decimal(0)), total=q(Decimal(0)), currency=tenant.currency,
                           coupon_code=cart.coupon_code if cart else None, coupon_error=None, has_issues=False)
        lines, issues, stock = self.priced_lines(cart)
        totals, coupon_error = self.totals(cart, lines)
        by_variant = {l.variant.id: l for l in lines}
        out: list[CartLineOut] = []
        for item in cart.items:
            line = by_variant.get(item.variant_id)
            if line is None:  # product deleted: show a placeholder row so the customer can remove it
                out.append(CartLineOut(id=item.id, product_id=uuid.UUID(int=0), variant_id=item.variant_id, product_name="Unavailable item",
                                       product_slug="", variant_name=None, image_url=None, unit_price=q(Decimal(0)), original_price=q(Decimal(0)),
                                       quantity=item.quantity, line_total=q(Decimal(0)), available_stock=0, issue="No longer available"))
                continue
            image = next((i.url for i in sorted(line.product.images, key=lambda i: (not i.is_primary, i.position))), None)
            out.append(CartLineOut(
                id=item.id, product_id=line.product.id, variant_id=line.variant.id, product_name=line.product.name,
                product_slug=line.product.slug, variant_name=None if line.variant.is_default else line.variant.name,
                image_url=image, unit_price=line.unit_price, original_price=line.original_price, quantity=item.quantity,
                line_total=line.line_total, available_stock=stock.get(line.variant.id, 0), issue=issues.get(line.variant.id),
            ))
        return CartOut(
            id=cart.id, items=out, item_count=sum(i.quantity for i in cart.items), subtotal=totals.subtotal, discount=totals.discount,
            tax=totals.tax, shipping=totals.shipping, total=totals.total, currency=tenant.currency, coupon_code=cart.coupon_code,
            coupon_error=coupon_error, has_issues=any(o.issue for o in out),
        )

    # ------------------------------------------------------------ mutations
    def add_item(self, data: CartItemAdd) -> CartOut:
        product = self.db.scalars(
            select(Product).where(Product.tenant_id == self.tenant_id, Product.id == data.product_id, Product.deleted_at.is_(None),
                                  Product.status == "active")
        ).first()
        if product is None:
            raise NotFound("Product not found", code="product_not_found")
        variants = list(self.db.scalars(select(ProductVariant).where(
            ProductVariant.tenant_id == self.tenant_id, ProductVariant.product_id == product.id,
            ProductVariant.deleted_at.is_(None), ProductVariant.is_active.is_(True))).all())
        variant = next((v for v in variants if v.id == data.variant_id), None) if data.variant_id else next(
            (v for v in variants if v.is_default), variants[0] if variants else None)
        if variant is None:
            raise NotFound("Variant not found", code="variant_not_found")
        cart = self.repo.for_customer(self.customer.id, create=True)
        assert cart is not None
        existing = next((i for i in cart.items if i.variant_id == variant.id), None)
        new_qty = data.quantity + (existing.quantity if existing else 0)
        inv = self.inv.for_variants([variant.id]).get(variant.id)
        available = max(inv.available, 0) if inv else 0
        if new_qty > available:
            raise Conflict(f"Only {available} unit(s) available", code="insufficient_stock", details={"available": available})
        if existing:
            existing.quantity = new_qty
        else:
            cart.items.append(CartItem(tenant_id=self.tenant_id, variant_id=variant.id, quantity=new_qty))
        self.db.commit()
        self.db.expire(cart, ["items"])
        return self.view()

    def update_item(self, item_id: uuid.UUID, quantity: int) -> CartOut:
        cart, item = self._item(item_id)
        inv = self.inv.for_variants([item.variant_id]).get(item.variant_id)
        available = max(inv.available, 0) if inv else 0
        if quantity > available:
            raise Conflict(f"Only {available} unit(s) available", code="insufficient_stock", details={"available": available})
        item.quantity = quantity
        self.db.commit()
        return self.view()

    def remove_item(self, item_id: uuid.UUID) -> CartOut:
        cart, item = self._item(item_id)
        cart.items.remove(item)
        self.db.commit()
        self.db.expire(cart, ["items"])
        return self.view()

    def clear(self) -> CartOut:
        cart = self.repo.for_customer(self.customer.id)
        if cart:
            cart.items.clear()
            cart.coupon_code = None
            self.db.commit()
            self.db.expire(cart, ["items"])
        return self.view()

    def apply_coupon(self, code: str) -> CartOut:
        cart = self.repo.for_customer(self.customer.id)
        if cart is None or not cart.items:
            raise BadRequest("Your cart is empty", code="cart_empty")
        lines, _, _ = self.priced_lines(cart)
        coupon, _ = CouponService(self.ctx, self.tenant_id).evaluate(code, self.customer.id, lines)  # raises CouponInvalid
        cart.coupon_code = coupon.code
        self.db.commit()
        return self.view()

    def remove_coupon(self) -> CartOut:
        cart = self.repo.for_customer(self.customer.id)
        if cart:
            cart.coupon_code = None
            self.db.commit()
        return self.view()

    def _item(self, item_id: uuid.UUID) -> tuple[Cart, CartItem]:
        cart = self.repo.for_customer(self.customer.id)
        item = next((i for i in cart.items if i.id == item_id), None) if cart else None
        if cart is None or item is None:
            raise NotFound("Cart item not found", code="cart_item_not_found")
        return cart, item
