"""Customer management (tenant side), customer self-service (profile, addresses, wishlist) and reviews."""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, select

from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import CUSTOMERS_MANAGE, CUSTOMERS_READ, REVIEWS_MODERATE
from app.models.customer import Address, Customer, Wishlist, WishlistItem
from app.models.product import Product
from app.models.review import Review
from app.repositories.catalog import ProductRepository
from app.repositories.sales import AddressRepository, CustomerRepository, OrderRepository, WishlistRepository
from app.schemas.commerce import (
    AddressIn,
    AddressUpdate,
    CustomerDetail,
    CustomerSelfUpdate,
    CustomerUpdate,
    ReviewCreate,
    ReviewOut,
)
from app.schemas.common import PageParams
from app.services.base import BaseService
from app.services.pricing import q


class CustomerService(BaseService):
    def __init__(self, ctx, tenant_id: uuid.UUID | None = None):
        super().__init__(ctx, tenant_id)
        self.repo = CustomerRepository(self.db, self.tenant_id)
        self.addresses = AddressRepository(self.db, self.tenant_id)

    # ------------------------------------------------------------ tenant side
    def search(self, q_: str | None, status: str | None, sort: str, params: PageParams):
        self.ctx.require(CUSTOMERS_READ)
        return self.repo.paginate(self.repo.search(q_, status, sort), params)

    def detail(self, customer_id: uuid.UUID) -> CustomerDetail:
        self.ctx.require(CUSTOMERS_READ)
        c = self.repo.get_or_404(customer_id)
        orders, spent, last = self.repo.stats(c.id)
        return CustomerDetail(
            id=c.id, email=c.email, full_name=c.full_name, phone=c.phone, status=c.status, created_at=c.created_at, notes=c.notes,
            total_orders=orders, total_spent=q(Decimal(spent or 0)), last_order_at=last, addresses=list(c.addresses),  # type: ignore[arg-type]
        )

    def update(self, customer_id: uuid.UUID, data: CustomerUpdate) -> Customer:
        self.ctx.require(CUSTOMERS_MANAGE)
        c = self.repo.get_or_404(customer_id)
        values = data.model_dump(exclude_unset=True)
        for k, v in values.items():
            setattr(c, k, v)
        self.audit("customer.updated", "customer", c.id, values)
        self.db.commit()
        return c

    # ------------------------------------------------------------ self service
    @property
    def me(self) -> Customer:
        if self.ctx.customer is None:
            raise Forbidden("Customer account required", code="customer_required")
        return self.ctx.customer

    def update_me(self, data: CustomerSelfUpdate) -> Customer:
        c = self.me
        values = data.model_dump(exclude_unset=True)
        for k, v in values.items():
            setattr(c, k, v)
        self.db.commit()
        return c

    def list_addresses(self) -> list[Address]:
        return list(self.db.scalars(self.addresses.for_customer(self.me.id)).all())

    def _clear_default(self, keep: uuid.UUID | None = None) -> None:
        for a in self.list_addresses():
            if a.is_default and a.id != keep:
                a.is_default = False

    def add_address(self, data: AddressIn) -> Address:
        existing = self.list_addresses()
        if len(existing) >= 20:
            raise BadRequest("Address limit reached", code="address_limit")
        addr = Address(customer_id=self.me.id, **data.model_dump())
        addr.is_default = data.is_default or not existing
        self.addresses.add(addr)
        self.db.flush()
        if addr.is_default:
            self._clear_default(addr.id)
        self.db.commit()
        return addr

    def update_address(self, address_id: uuid.UUID, data: AddressUpdate) -> Address:
        addr = self.addresses.get_owned(address_id, self.me.id)
        if addr is None:
            raise NotFound("Address not found", code="address_not_found")
        for k, v in data.model_dump(exclude_unset=True).items():
            if v is not None:
                setattr(addr, k, v.upper() if k == "country" else v)
        if addr.is_default:
            self._clear_default(addr.id)
        self.db.commit()
        return addr

    def delete_address(self, address_id: uuid.UUID) -> None:
        addr = self.addresses.get_owned(address_id, self.me.id)
        if addr is None:
            raise NotFound("Address not found", code="address_not_found")
        self.db.delete(addr)
        self.db.commit()

    # ------------------------------------------------------------ wishlist
    def _wishlist(self, create: bool = False) -> Wishlist | None:
        repo = WishlistRepository(self.db, self.tenant_id)
        wl = repo.for_customer(self.me.id)
        if wl is None and create:
            wl = Wishlist(customer_id=self.me.id)
            repo.add(wl)
            self.db.flush()
        return wl

    def wishlist_products(self) -> list[Product]:
        wl = self._wishlist()
        return [i.product for i in wl.items if i.product and i.product.deleted_at is None and i.product.status == "active"] if wl else []

    def wishlist_add(self, product_id: uuid.UUID) -> None:
        product = ProductRepository(self.db, self.tenant_id).get_or_404(product_id)
        if product.status != "active":
            raise NotFound("Product not found", code="product_not_found")
        wl = self._wishlist(create=True)
        assert wl is not None
        if not any(i.product_id == product.id for i in wl.items):
            wl.items.append(WishlistItem(tenant_id=self.tenant_id, product_id=product.id))
            self.db.commit()

    def wishlist_remove(self, product_id: uuid.UUID) -> None:
        wl = self._wishlist()
        if wl:
            for item in list(wl.items):
                if item.product_id == product_id:
                    wl.items.remove(item)
            self.db.commit()


class ReviewService(BaseService):
    def _out(self, r: Review) -> ReviewOut:
        return ReviewOut(id=r.id, product_id=r.product_id, rating=r.rating, title=r.title, comment=r.comment,
                         customer_name=(r.customer.full_name.split(" ")[0] if r.customer else "Customer"),
                         is_visible=r.is_visible, created_at=r.created_at)

    def list_for_product(self, product_id: uuid.UUID, params: PageParams) -> tuple[list[ReviewOut], int]:
        ProductRepository(self.db, self.tenant_id).get_or_404(product_id)
        stmt = select(Review).where(Review.tenant_id == self.tenant_id, Review.product_id == product_id)
        if not self.ctx.has(REVIEWS_MODERATE) or self.ctx.role == "customer":
            stmt = stmt.where(Review.is_visible.is_(True))
        stmt = stmt.order_by(Review.created_at.desc(), Review.id)
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.scalars(stmt.limit(params.page_size).offset(params.offset)).unique().all()
        return [self._out(r) for r in rows], int(total)

    def create(self, product_id: uuid.UUID, data: ReviewCreate) -> ReviewOut:
        cust = self.ctx.customer
        if cust is None:
            raise Forbidden("Customer account required", code="customer_required")
        product = ProductRepository(self.db, self.tenant_id).get_or_404(product_id)
        order = OrderRepository(self.db, self.tenant_id).has_delivered_purchase(cust.id, product.id)
        if order is None:
            raise Forbidden("You can review products after they have been delivered to you", code="review_not_allowed")
        if self.db.scalar(select(func.count()).select_from(Review).where(
                Review.tenant_id == self.tenant_id, Review.product_id == product.id, Review.customer_id == cust.id)):
            raise Conflict("You have already reviewed this product", code="already_reviewed")
        review = Review(tenant_id=self.tenant_id, product_id=product.id, customer_id=cust.id, order_id=order.id, **data.model_dump())
        self.db.add(review)
        self.db.flush()
        self._recalculate(product)
        self.db.commit()
        self.db.refresh(review)
        return self._out(review)

    def set_visibility(self, review_id: uuid.UUID, visible: bool) -> ReviewOut:
        self.ctx.require(REVIEWS_MODERATE)
        review = self.db.scalars(select(Review).where(Review.tenant_id == self.tenant_id, Review.id == review_id)).unique().first()
        if review is None:
            raise NotFound("Review not found", code="review_not_found")
        review.is_visible = visible
        self.db.flush()
        product = self.db.get(Product, review.product_id)
        if product:
            self._recalculate(product)
        self.audit("review.moderated", "review", review.id, {"visible": visible})
        self.db.commit()
        return self._out(review)

    def _recalculate(self, product: Product) -> None:
        avg, count = self.db.execute(
            select(func.coalesce(func.avg(Review.rating), 0), func.count(Review.id)).where(
                Review.tenant_id == self.tenant_id, Review.product_id == product.id, Review.is_visible.is_(True))
        ).one()
        product.rating_avg = q(Decimal(str(avg)))
        product.rating_count = int(count)
