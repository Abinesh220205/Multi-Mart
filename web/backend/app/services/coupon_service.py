"""Coupon CRUD and eligibility validation (always evaluated on the server)."""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select

from app.core.database import as_aware, utcnow
from app.core.errors import BadRequest, Conflict, Unprocessable
from app.core.permissions import COUPONS_MANAGE
from app.models.coupon import Coupon, CouponProduct
from app.models.product import Product
from app.repositories.sales import CouponRepository
from app.schemas.commerce import CouponCreate, CouponOut, CouponUpdate
from app.services.base import BaseService
from app.services.pricing import HUNDRED, PricedLine, q


class CouponInvalid(Unprocessable):
    code = "coupon_invalid"


class CouponService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        self.repo = CouponRepository(self.db, self.tenant_id)

    # ------------------------------------------------------------ validation
    def evaluate(
        self, code: str, customer_id: uuid.UUID, lines: list[PricedLine], *, lock: bool = False
    ) -> tuple[Coupon, Decimal]:
        """Return (coupon, discount) or raise CouponInvalid with a human readable reason."""
        coupon = self.repo.by_code(code, for_update=lock)
        if coupon is None or not coupon.is_active:
            raise CouponInvalid("This coupon code is not valid")
        now = utcnow()
        if coupon.starts_at and as_aware(coupon.starts_at) > now:
            raise CouponInvalid("This coupon is not active yet")
        if coupon.expires_at and as_aware(coupon.expires_at) < now:
            raise CouponInvalid("This coupon has expired")
        if coupon.customer_id and coupon.customer_id != customer_id:
            raise CouponInvalid("This coupon is not valid for your account")
        if coupon.usage_limit is not None and self.repo.usage_counts(coupon.id) >= coupon.usage_limit:
            raise CouponInvalid("This coupon has reached its usage limit")
        if coupon.per_customer_limit is not None and self.repo.usage_counts(coupon.id, customer_id) >= coupon.per_customer_limit:
            raise CouponInvalid("You have already used this coupon the maximum number of times")

        subtotal = q(sum((l.line_total for l in lines), Decimal("0")))
        if subtotal < Decimal(coupon.min_order_value or 0):
            raise CouponInvalid(f"Minimum order value for this coupon is {q(Decimal(coupon.min_order_value))}")
        allowed = {cp.product_id for cp in coupon.products}
        eligible = q(sum((l.line_total for l in lines if not allowed or l.product.id in allowed), Decimal("0")))
        if eligible <= 0:
            raise CouponInvalid("This coupon does not apply to the items in your cart")

        if coupon.discount_type == "percentage":
            discount = q(eligible * Decimal(coupon.value) / HUNDRED)
        else:
            discount = q(min(Decimal(coupon.value), eligible))
        if coupon.max_discount is not None:
            discount = min(discount, q(Decimal(coupon.max_discount)))
        return coupon, min(discount, eligible)

    # ------------------------------------------------------------ CRUD
    def _out(self, c: Coupon, used: int) -> CouponOut:
        return CouponOut(
            id=c.id, code=c.code, description=c.description, discount_type=c.discount_type, value=c.value,
            min_order_value=c.min_order_value, max_discount=c.max_discount, starts_at=c.starts_at, expires_at=c.expires_at,
            usage_limit=c.usage_limit, per_customer_limit=c.per_customer_limit, customer_id=c.customer_id,
            product_ids=[p.product_id for p in c.products], is_active=c.is_active, used_count=used, created_at=c.created_at,
        )

    def list(self) -> list[CouponOut]:
        coupons = self.repo.list_all(self.repo.query().order_by(Coupon.created_at.desc()))
        used = self.repo.used_counts([c.id for c in coupons])
        return [self._out(c, used.get(c.id, 0)) for c in coupons]

    def get(self, coupon_id: uuid.UUID) -> CouponOut:
        c = self.repo.get_or_404(coupon_id)
        return self._out(c, self.repo.usage_counts(c.id))

    def _validate_products(self, product_ids: list[uuid.UUID]) -> list[uuid.UUID]:
        ids = set(product_ids)
        if not ids:
            return []
        found = set(self.db.scalars(select(Product.id).where(Product.tenant_id == self.tenant_id, Product.id.in_(ids), Product.deleted_at.is_(None))).all())
        if found != ids:
            raise BadRequest("One or more products were not found", code="product_not_found")
        return list(ids)

    def create(self, data: CouponCreate) -> CouponOut:
        self.ctx.require(COUPONS_MANAGE)
        code = data.code.strip().upper()
        if self.repo.by_code(code):
            raise Conflict("A coupon with this code already exists", code="coupon_code_taken")
        if data.discount_type == "percentage" and data.value > 100:
            raise BadRequest("Percentage must be between 0 and 100", code="invalid_value")
        if data.starts_at and data.expires_at and data.expires_at <= data.starts_at:
            raise BadRequest("Expiry must be after the start date", code="invalid_dates")
        if data.customer_id:
            from app.repositories.sales import CustomerRepository

            CustomerRepository(self.db, self.tenant_id).get_or_404(data.customer_id)
        product_ids = self._validate_products(data.product_ids)
        coupon = Coupon(**data.model_dump(exclude={"product_ids", "code"}), code=code)
        self.repo.add(coupon)
        self.db.flush()
        for pid in product_ids:
            self.db.add(CouponProduct(tenant_id=self.tenant_id, coupon_id=coupon.id, product_id=pid))
        self.audit("coupon.created", "coupon", coupon.id, {"code": code})
        self.db.commit()
        self.db.refresh(coupon)
        return self._out(coupon, 0)

    def update(self, coupon_id: uuid.UUID, data: CouponUpdate) -> CouponOut:
        self.ctx.require(COUPONS_MANAGE)
        coupon = self.repo.get_or_404(coupon_id)
        values = data.model_dump(exclude_unset=True)
        product_ids = values.pop("product_ids", None)
        if "value" in values and values["value"] is not None and coupon.discount_type == "percentage" and values["value"] > 100:
            raise BadRequest("Percentage must be between 0 and 100", code="invalid_value")
        for k, v in values.items():
            setattr(coupon, k, v)
        if product_ids is not None:
            wanted = set(self._validate_products(product_ids))
            for cp in list(coupon.products):
                if cp.product_id not in wanted:
                    coupon.products.remove(cp)
            have = {cp.product_id for cp in coupon.products}
            for pid in wanted - have:
                coupon.products.append(CouponProduct(tenant_id=self.tenant_id, product_id=pid))
        self.audit("coupon.updated", "coupon", coupon.id, values)
        self.db.commit()
        return self._out(coupon, self.repo.usage_counts(coupon.id))

    def delete(self, coupon_id: uuid.UUID) -> None:
        self.ctx.require(COUPONS_MANAGE)
        coupon = self.repo.get_or_404(coupon_id)
        coupon.deleted_at, coupon.is_active = utcnow(), False
        coupon.code = f"{coupon.code}--DEL-{coupon.id.hex[:6].upper()}"[:40]
        self.audit("coupon.deleted", "coupon", coupon.id)
        self.db.commit()
