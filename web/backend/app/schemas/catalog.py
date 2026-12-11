from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Money, ORMModel


# ----------------------------------------------------------------- categories
class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    parent_id: uuid.UUID | None = None
    image_url: str | None = Field(default=None, max_length=500)
    sort_order: int = 0
    is_active: bool = True


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    parent_id: uuid.UUID | None = None
    image_url: str | None = Field(default=None, max_length=500)
    sort_order: int | None = None
    is_active: bool | None = None


class CategoryOut(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    parent_id: uuid.UUID | None
    image_url: str | None
    sort_order: int
    is_active: bool
    product_count: int = 0


# ----------------------------------------------------------------- products
def _check_image_url(v: str) -> str:
    if not (v.startswith("https://") or v.startswith("http://") or v.startswith("/uploads/")):
        raise ValueError("Image URL must be http(s) or an uploaded file")
    return v


class ImageIn(BaseModel):
    url: str = Field(max_length=500)
    alt: str | None = Field(default=None, max_length=200)
    is_primary: bool = False

    @field_validator("url")
    @classmethod
    def check_url(cls, v: str) -> str:
        return _check_image_url(v)


class ImageOut(ORMModel):
    id: uuid.UUID
    url: str
    alt: str | None
    position: int
    is_primary: bool


class VariantIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    sku: str | None = Field(default=None, max_length=64)
    price_override: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    attributes: dict[str, str] = {}
    stock: int = Field(default=0, ge=0, le=10_000_000)
    is_active: bool = True


class VariantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    sku: str | None = Field(default=None, max_length=64)
    price_override: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    clear_price_override: bool = False
    attributes: dict[str, str] | None = None
    is_active: bool | None = None


class VariantOut(BaseModel):
    id: uuid.UUID
    name: str
    sku: str
    attributes: dict
    price_override: Money | None
    effective_price: Money
    is_default: bool
    is_active: bool
    available_stock: int


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)
    category_id: uuid.UUID | None = None
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    discount_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    sku: str | None = Field(default=None, max_length=64)
    status: Literal["draft", "active", "archived"] = "active"
    is_featured: bool = False
    initial_stock: int = Field(default=0, ge=0, le=10_000_000)
    low_stock_threshold: int | None = Field(default=None, ge=0, le=1_000_000)
    images: list[ImageIn] = []
    variants: list[VariantIn] = []


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)
    category_id: uuid.UUID | None = None
    clear_category: bool = False
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    discount_percent: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    sku: str | None = Field(default=None, max_length=64)
    status: Literal["draft", "active", "archived"] | None = None
    is_featured: bool | None = None


class ProductOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    sku: str
    category_id: uuid.UUID | None
    category_name: str | None
    price: Money
    discount_percent: Money
    effective_price: Money
    status: str
    is_featured: bool
    rating_avg: Money
    rating_count: int
    images: list[ImageOut]
    variants: list[VariantOut]
    available_stock: int
    in_stock: bool
    created_at: datetime


class ProductFilters(BaseModel):
    q: str | None = None
    category_id: uuid.UUID | None = None
    category_slug: str | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    status: str | None = None
    in_stock: bool | None = None
    featured: bool | None = None
    sort: Literal["newest", "price_asc", "price_desc", "name", "rating", "oldest"] = "newest"


# ----------------------------------------------------------------- inventory
class InventoryAdjust(BaseModel):
    variant_id: uuid.UUID | None = None  # default variant when omitted
    quantity_change: int | None = Field(default=None, ge=-10_000_000, le=10_000_000)
    set_quantity: int | None = Field(default=None, ge=0, le=10_000_000)
    low_stock_threshold: int | None = Field(default=None, ge=0, le=1_000_000)
    reason: str = Field(default="manual adjustment", min_length=1, max_length=255)


class InventoryOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID
    product_name: str
    variant_name: str
    sku: str
    quantity_on_hand: int
    quantity_reserved: int
    available: int
    low_stock_threshold: int
    is_low: bool


class StockMovementOut(ORMModel):
    id: uuid.UUID
    product_id: uuid.UUID
    variant_id: uuid.UUID
    movement_type: str
    quantity_change: int
    reserved_change: int
    on_hand_after: int
    reserved_after: int
    reference_type: str | None
    reference_id: str | None
    note: str | None
    created_by: uuid.UUID | None
    created_at: datetime
