from __future__ import annotations

import re
import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import Money, ORMModel

RESERVED_SLUGS = {"www", "app", "api", "admin", "store", "static", "assets", "login", "register", "platform", "mail"}
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])$")


class TenantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str = Field(min_length=3, max_length=63)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=2000)
    currency: str = Field(default="INR", min_length=3, max_length=3)

    @field_validator("slug")
    @classmethod
    def valid_slug(cls, v: str) -> str:
        v = v.lower().strip()
        if not SLUG_RE.fullmatch(v) or v in RESERVED_SLUGS:
            raise ValueError("Slug must be 3-63 chars of lowercase letters, digits and hyphens and not reserved")
        return v

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str) -> str:
        return v.upper()


STOREFRONT_LAYOUTS = {"classic", "boutique", "tech", "fresh", "home"}


class TenantUpdate(BaseModel):
    """Profile + business settings. slug / status / tenant_id can never be changed here."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    description: str | None = Field(default=None, max_length=2000)
    logo_url: str | None = Field(default=None, max_length=500)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    tax_rate: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    shipping_flat_rate: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    free_shipping_threshold: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    clear_free_shipping_threshold: bool = False
    storefront: dict | None = None

    @field_validator("logo_url")
    @classmethod
    def _logo(cls, v: str | None) -> str | None:
        if v and not (v.startswith(("http://", "https://", "/uploads/"))):
            raise ValueError("Logo must be an http(s) URL or an uploaded file")
        return v or None

    @field_validator("storefront")
    @classmethod
    def _storefront(cls, v: dict | None) -> dict | None:
        if v is None:
            return v
        layout = v.get("layout")
        if layout is not None and layout not in STOREFRONT_LAYOUTS:
            raise ValueError("Unknown storefront layout")
        for key in ("banner_url", "hero_image"):
            url = v.get(key)
            if url and not str(url).startswith(("http://", "https://", "/uploads/")):
                raise ValueError(f"{key} must be an http(s) URL or an uploaded file")
        return v


class TenantOut(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    email: str | None
    phone: str | None
    description: str | None
    logo_url: str | None
    currency: str
    tax_rate: Money
    shipping_flat_rate: Money
    free_shipping_threshold: Money | None
    storefront: dict
    custom_domain: str | None
    created_at: datetime


class PublicTenantOut(ORMModel):
    """What an anonymous visitor may see about a store."""

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    logo_url: str | None
    currency: str
    storefront: dict
    free_shipping_threshold: Money | None
    shipping_flat_rate: Money
    tax_rate: Money
    payment_methods: list[str] = []  # subset of {"razorpay", "cod"} the store currently accepts


class PaymentSettingsIn(BaseModel):
    razorpay_enabled: bool | None = None
    cod_enabled: bool | None = None
    razorpay_key_id: str | None = Field(default=None, max_length=80)
    razorpay_key_secret: str | None = Field(default=None, max_length=120)
    razorpay_webhook_secret: str | None = Field(default=None, max_length=120)


class PaymentSettingsOut(BaseModel):
    razorpay_enabled: bool
    cod_enabled: bool
    razorpay_key_id: str | None
    has_key_secret: bool
    has_webhook_secret: bool
    gateway_mode: str  # tenant | platform | mock | unconfigured
    webhook_url_path: str


class EmployeeCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    job_title: str | None = Field(default=None, max_length=100)
    extra_permissions: list[str] = []


class EmployeeUpdate(BaseModel):
    job_title: str | None = Field(default=None, max_length=100)
    extra_permissions: list[str] | None = None
    is_active: bool | None = None


class EmployeeOut(BaseModel):
    id: uuid.UUID  # membership id
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    job_title: str | None
    extra_permissions: list[str]
    permissions: list[str]
    is_active: bool
    created_at: datetime


class AuditLogOut(ORMModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    action: str
    entity_type: str | None
    entity_id: str | None
    changes: dict
    ip: str | None
    created_at: datetime
