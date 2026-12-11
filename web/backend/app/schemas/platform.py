from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import Money, ORMModel


class PlanCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    price_monthly: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    price_yearly: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    max_products: int = Field(ge=1, le=1_000_000)
    max_staff: int = Field(ge=0, le=10_000)
    features: list[str] = []
    is_active: bool = True


class PlanUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    price_monthly: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    price_yearly: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    max_products: int | None = Field(default=None, ge=1, le=1_000_000)
    max_staff: int | None = Field(default=None, ge=0, le=10_000)
    features: list[str] | None = None
    is_active: bool | None = None


class PlanOut(ORMModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    price_monthly: Money
    price_yearly: Money
    max_products: int
    max_staff: int
    features: list
    is_active: bool


class SubscribeRequest(BaseModel):
    plan_code: str
    billing_cycle: Literal["monthly", "yearly"] = "monthly"


class SubscriptionOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    tenant_name: str | None = None
    plan: PlanOut
    status: str
    billing_cycle: str
    current_period_end: datetime | None
    trial_ends_at: datetime | None
    products_used: int | None = None
    staff_used: int | None = None


class SubscriptionPaymentOut(ORMModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    tenant_name: str | None = None
    subscription_id: uuid.UUID
    amount: Money
    currency: str
    status: str
    reference: str | None
    paid_at: datetime | None
    created_at: datetime


class SubscriptionPaymentUpdate(BaseModel):
    status: Literal["paid", "failed", "refunded"]
    reference: str | None = Field(default=None, max_length=80)


class TenantStatusUpdate(BaseModel):
    status: Literal["active", "suspended"]
    reason: str | None = Field(default=None, max_length=255)


class AdminTenantOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    email: str | None
    plan_code: str | None
    subscription_status: str | None
    product_count: int
    order_count: int
    customer_count: int
    revenue: Money
    created_at: datetime


class AdminUserOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    account_type: str
    is_active: bool
    email_verified: bool
    last_login_at: datetime | None
    created_at: datetime


class AdminUserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=8, max_length=128)


class AdminUserUpdate(BaseModel):
    is_active: bool | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=150)


class PlatformSettingsIn(BaseModel):
    settings: dict
