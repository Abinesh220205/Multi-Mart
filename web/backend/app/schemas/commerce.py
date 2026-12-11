from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Money, ORMModel


# ----------------------------------------------------------------- customers & addresses
class AddressIn(BaseModel):
    label: str | None = Field(default=None, max_length=50)
    full_name: str = Field(min_length=1, max_length=150)
    phone: str = Field(min_length=7, max_length=30)
    line1: str = Field(min_length=1, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=3, max_length=20)
    country: str = Field(default="IN", min_length=2, max_length=2)
    is_default: bool = False

    @field_validator("country")
    @classmethod
    def upper_country(cls, v: str) -> str:
        return v.upper()


class AddressUpdate(BaseModel):
    label: str | None = Field(default=None, max_length=50)
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    line1: str | None = Field(default=None, min_length=1, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, min_length=1, max_length=100)
    state: str | None = Field(default=None, min_length=1, max_length=100)
    postal_code: str | None = Field(default=None, min_length=3, max_length=20)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    is_default: bool | None = None


class AddressOut(ORMModel):
    id: uuid.UUID
    label: str | None
    full_name: str
    phone: str
    line1: str
    line2: str | None
    city: str
    state: str
    postal_code: str
    country: str
    is_default: bool


class CustomerOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    status: str
    created_at: datetime


class CustomerDetail(CustomerOut):
    notes: str | None
    total_orders: int
    total_spent: Money
    last_order_at: datetime | None
    addresses: list[AddressOut]


class CustomerUpdate(BaseModel):
    status: Literal["active", "blocked"] | None = None
    notes: str | None = Field(default=None, max_length=2000)


class CustomerSelfUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)


# ----------------------------------------------------------------- cart
class CartItemAdd(BaseModel):
    product_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    quantity: int = Field(default=1, ge=1, le=100)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=100)


class CouponApply(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class CartLineOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID
    product_name: str
    product_slug: str
    variant_name: str | None
    image_url: str | None
    unit_price: Money
    original_price: Money
    quantity: int
    line_total: Money
    available_stock: int
    issue: str | None = None


class CartOut(BaseModel):
    id: uuid.UUID | None
    items: list[CartLineOut]
    item_count: int
    subtotal: Money
    discount: Money
    tax: Money
    shipping: Money
    total: Money
    currency: str
    coupon_code: str | None
    coupon_error: str | None
    has_issues: bool


# ----------------------------------------------------------------- orders
class OrderCreate(BaseModel):
    address_id: uuid.UUID
    payment_method: Literal["razorpay", "cod"]
    notes: str | None = Field(default=None, max_length=1000)


class OrderItemOut(ORMModel):
    id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID
    product_name: str
    variant_name: str | None
    sku: str
    unit_price: Money
    quantity: int
    line_total: Money


class ShipmentOut(ORMModel):
    carrier: str | None
    tracking_number: str | None
    tracking_url: str | None
    status: str
    shipped_at: datetime | None
    delivered_at: datetime | None


class StatusHistoryOut(ORMModel):
    from_status: str | None
    to_status: str
    note: str | None
    changed_by: uuid.UUID | None
    created_at: datetime


class OrderSummary(ORMModel):
    id: uuid.UUID
    order_number: str
    status: str
    payment_status: str
    payment_method: str
    total: Money
    currency: str
    customer_id: uuid.UUID
    customer_name: str | None = None
    customer_email: str | None = None
    assigned_to_id: uuid.UUID | None
    item_count: int = 0
    placed_at: datetime


class OrderDetail(OrderSummary):
    subtotal: Money
    discount_total: Money
    tax_total: Money
    shipping_total: Money
    coupon_code: str | None
    shipping_address: dict
    notes: str | None
    return_reason: str | None
    items: list[OrderItemOut]
    shipment: ShipmentOut | None
    history: list[StatusHistoryOut]
    expires_at: datetime | None


class OrderStatusUpdate(BaseModel):
    status: Literal[
        "PENDING", "CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED", "CANCELLED", "RETURN_REQUESTED", "RETURNED", "REFUNDED"
    ]
    note: str | None = Field(default=None, max_length=500)
    carrier: str | None = Field(default=None, max_length=80)
    tracking_number: str | None = Field(default=None, max_length=80)
    tracking_url: str | None = Field(default=None, max_length=500)


class OrderAssign(BaseModel):
    user_id: uuid.UUID | None = None  # None un-assigns


class OrderCancel(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class ReturnRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


# ----------------------------------------------------------------- payments
class PaymentCreateRequest(BaseModel):
    order_id: uuid.UUID


class PaymentOrderOut(BaseModel):
    payment_id: uuid.UUID
    provider: str
    key_id: str
    provider_order_id: str
    amount: int  # smallest currency unit (paise)
    currency: str
    order_number: str
    mock: bool = False


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str = Field(max_length=80)
    razorpay_payment_id: str = Field(max_length=80)
    razorpay_signature: str = Field(max_length=200)


class PaymentOut(ORMModel):
    id: uuid.UUID
    order_id: uuid.UUID
    provider: str
    provider_order_id: str
    provider_payment_id: str | None
    amount: Money
    refunded_amount: Money
    currency: str
    status: str
    failure_reason: str | None
    paid_at: datetime | None
    created_at: datetime


class RefundRequest(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(default="Refund requested", max_length=255)


class MockPayRequest(BaseModel):
    provider_order_id: str
    fail: bool = False


# ----------------------------------------------------------------- coupons
class CouponCreate(BaseModel):
    code: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    description: str | None = Field(default=None, max_length=255)
    discount_type: Literal["percentage", "fixed"]
    value: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    min_order_value: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    max_discount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    usage_limit: int | None = Field(default=None, ge=1)
    per_customer_limit: int | None = Field(default=None, ge=1)
    customer_id: uuid.UUID | None = None
    product_ids: list[uuid.UUID] = []
    is_active: bool = True


class CouponUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=255)
    value: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    min_order_value: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    max_discount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    usage_limit: int | None = Field(default=None, ge=1)
    per_customer_limit: int | None = Field(default=None, ge=1)
    product_ids: list[uuid.UUID] | None = None
    is_active: bool | None = None


class CouponOut(BaseModel):
    id: uuid.UUID
    code: str
    description: str | None
    discount_type: str
    value: Money
    min_order_value: Money
    max_discount: Money | None
    starts_at: datetime | None
    expires_at: datetime | None
    usage_limit: int | None
    per_customer_limit: int | None
    customer_id: uuid.UUID | None
    product_ids: list[uuid.UUID]
    is_active: bool
    used_count: int
    created_at: datetime


# ----------------------------------------------------------------- reviews, wishlist, notifications
class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: str | None = Field(default=None, max_length=150)
    comment: str | None = Field(default=None, max_length=3000)


class ReviewOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    rating: int
    title: str | None
    comment: str | None
    customer_name: str
    is_visible: bool
    created_at: datetime


class NotificationOut(ORMModel):
    id: uuid.UUID
    type: str
    title: str
    message: str | None
    data: dict
    is_read: bool
    created_at: datetime
