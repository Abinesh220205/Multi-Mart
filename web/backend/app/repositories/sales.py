from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import selectinload

from app.models.coupon import Coupon, CouponUsage
from app.models.customer import Address, Customer, Wishlist
from app.models.order import Cart, Order, OrderItem
from app.models.payment import Payment
from app.repositories.base import TenantRepository


class CustomerRepository(TenantRepository[Customer]):
    model = Customer
    label = "Customer"

    def by_user(self, user_id: uuid.UUID) -> Customer | None:
        return self.db.scalars(self.query().where(Customer.user_id == user_id)).first()

    def search(self, q: str | None, status: str | None, sort: str) -> Select:
        stmt = self.query()
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(Customer.email).like(like),
                    func.lower(Customer.full_name).like(like),
                    func.lower(func.coalesce(Customer.phone, "")).like(like),
                )
            )
        if status:
            stmt = stmt.where(Customer.status == status)
        order = {
            "newest": Customer.created_at.desc(),
            "oldest": Customer.created_at.asc(),
            "name": func.lower(Customer.full_name).asc(),
        }.get(sort, Customer.created_at.desc())
        return stmt.order_by(order, Customer.id)

    def stats(self, customer_id: uuid.UUID) -> tuple[int, object, datetime | None]:
        row = self.db.execute(
            select(func.count(Order.id), func.coalesce(func.sum(Order.total), 0), func.max(Order.placed_at)).where(
                Order.tenant_id == self.tenant_id,
                Order.customer_id == customer_id,
                Order.status.in_(("CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED", "RETURN_REQUESTED")),
            )
        ).one()
        return int(row[0]), row[1], row[2]


class AddressRepository(TenantRepository[Address]):
    model = Address
    label = "Address"

    def for_customer(self, customer_id: uuid.UUID) -> Select:
        return self.query().where(Address.customer_id == customer_id).order_by(Address.is_default.desc(), Address.created_at)

    def get_owned(self, address_id: uuid.UUID, customer_id: uuid.UUID) -> Address | None:
        return self.db.scalars(self.query().where(Address.id == address_id, Address.customer_id == customer_id)).first()


class WishlistRepository(TenantRepository[Wishlist]):
    model = Wishlist
    label = "Wishlist"

    def for_customer(self, customer_id: uuid.UUID) -> Wishlist | None:
        return self.db.scalars(self.query().where(Wishlist.customer_id == customer_id)).first()


class CartRepository(TenantRepository[Cart]):
    model = Cart
    label = "Cart"

    def for_customer(self, customer_id: uuid.UUID, *, create: bool = False) -> Cart | None:
        cart = self.db.scalars(
            self.query().where(Cart.customer_id == customer_id).options(selectinload(Cart.items))
        ).first()
        if cart is None and create:
            cart = Cart(customer_id=customer_id)
            self.add(cart)
            self.db.flush()
        return cart


class OrderRepository(TenantRepository[Order]):
    model = Order
    label = "Order"

    def detail_options(self):
        return (
            selectinload(Order.items),
            selectinload(Order.history),
            selectinload(Order.shipment),
        )

    def get_detail(self, order_id: uuid.UUID, *, for_update: bool = False) -> Order | None:
        return self.get(order_id, for_update=for_update, options=self.detail_options())

    def by_number(self, number: str) -> Order | None:
        return self.db.scalars(self.query().where(Order.order_number == number)).first()

    def by_idempotency_key(self, customer_id: uuid.UUID, key: str) -> Order | None:
        return self.db.scalars(
            self.query().where(Order.customer_id == customer_id, Order.idempotency_key == key).options(*self.detail_options())
        ).first()

    def number_exists(self, number: str) -> bool:
        return bool(self.db.scalar(select(func.count()).select_from(Order).where(Order.tenant_id == self.tenant_id, Order.order_number == number)))

    def item_counts(self, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not order_ids:
            return {}
        rows = self.db.execute(
            select(OrderItem.order_id, func.coalesce(func.sum(OrderItem.quantity), 0))
            .where(OrderItem.tenant_id == self.tenant_id, OrderItem.order_id.in_(order_ids))
            .group_by(OrderItem.order_id)
        ).all()
        return {oid: int(n) for oid, n in rows}

    def has_delivered_purchase(self, customer_id: uuid.UUID, product_id: uuid.UUID) -> Order | None:
        return self.db.scalars(
            select(Order)
            .join(OrderItem, OrderItem.order_id == Order.id)
            .where(
                Order.tenant_id == self.tenant_id,
                OrderItem.tenant_id == self.tenant_id,
                Order.customer_id == customer_id,
                OrderItem.product_id == product_id,
                Order.status == "DELIVERED",
            )
            .limit(1)
        ).first()


class PaymentRepository(TenantRepository[Payment]):
    model = Payment
    label = "Payment"

    def by_provider_order(self, provider_order_id: str, *, for_update: bool = False) -> Payment | None:
        stmt = self.query().where(Payment.provider_order_id == provider_order_id)
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalars(stmt).first()

    def for_order(self, order_id: uuid.UUID) -> list[Payment]:
        return list(self.db.scalars(self.query().where(Payment.order_id == order_id).order_by(Payment.created_at.desc())).all())


class CouponRepository(TenantRepository[Coupon]):
    model = Coupon
    label = "Coupon"

    def by_code(self, code: str, *, for_update: bool = False) -> Coupon | None:
        stmt = self.query().where(Coupon.code == code.strip().upper())
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalars(stmt).unique().first()

    def usage_counts(self, coupon_id: uuid.UUID, customer_id: uuid.UUID | None = None) -> int:
        stmt = select(func.count()).select_from(CouponUsage).where(
            CouponUsage.tenant_id == self.tenant_id, CouponUsage.coupon_id == coupon_id, CouponUsage.released_at.is_(None)
        )
        if customer_id:
            stmt = stmt.where(CouponUsage.customer_id == customer_id)
        return int(self.db.scalar(stmt) or 0)

    def used_counts(self, coupon_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not coupon_ids:
            return {}
        rows = self.db.execute(
            select(CouponUsage.coupon_id, func.count(CouponUsage.id))
            .where(CouponUsage.tenant_id == self.tenant_id, CouponUsage.coupon_id.in_(coupon_ids), CouponUsage.released_at.is_(None))
            .group_by(CouponUsage.coupon_id)
        ).all()
        return {cid: int(n) for cid, n in rows}
