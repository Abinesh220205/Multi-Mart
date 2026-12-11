"""Server-side price calculation. Prices from the client are never accepted - only variant ids and quantities."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from app.models.coupon import Coupon
    from app.models.product import Product, ProductVariant
    from app.models.tenant import Tenant

CENT = Decimal("0.01")
HUNDRED = Decimal(100)
ZERO = Decimal("0.00")


def q(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def base_price(product: "Product", variant: "ProductVariant | None") -> Decimal:
    if variant is not None and variant.price_override is not None:
        return Decimal(variant.price_override)
    return Decimal(product.price)


def unit_price_for(product: "Product", variant: "ProductVariant | None") -> Decimal:
    """List price minus the product discount, rounded to cents."""
    discount = Decimal(product.discount_percent or 0)
    return q(base_price(product, variant) * (HUNDRED - discount) / HUNDRED)


@dataclass
class PricedLine:
    product: "Product"
    variant: "ProductVariant"
    quantity: int
    unit_price: Decimal
    original_price: Decimal

    @property
    def line_total(self) -> Decimal:
        return q(self.unit_price * self.quantity)


@dataclass
class Totals:
    subtotal: Decimal = ZERO
    discount: Decimal = ZERO
    tax: Decimal = ZERO
    shipping: Decimal = ZERO
    total: Decimal = ZERO
    coupon: "Coupon | None" = None
    lines: list[PricedLine] = field(default_factory=list)


def price_line(product: "Product", variant: "ProductVariant", quantity: int) -> PricedLine:
    return PricedLine(
        product=product,
        variant=variant,
        quantity=quantity,
        unit_price=unit_price_for(product, variant),
        original_price=q(base_price(product, variant)),
    )


def compute_totals(tenant: "Tenant", lines: list[PricedLine], discount: Decimal, coupon: "Coupon | None" = None) -> Totals:
    subtotal = q(sum((l.line_total for l in lines), ZERO))
    discount = min(q(discount), subtotal)
    taxable = subtotal - discount
    tax = q(taxable * Decimal(tenant.tax_rate or 0) / HUNDRED)
    shipping = ZERO
    if lines:
        flat = q(Decimal(tenant.shipping_flat_rate or 0))
        threshold = tenant.free_shipping_threshold
        shipping = ZERO if (threshold is not None and taxable >= Decimal(threshold)) else flat
    return Totals(
        subtotal=subtotal,
        discount=discount,
        tax=tax,
        shipping=shipping,
        total=q(taxable + tax + shipping),
        coupon=coupon,
        lines=lines,
    )
