import uuid
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from app.api.deps import get_optional_ctx, require_permission
from app.core.permissions import PRODUCTS_WRITE
from app.core.tenant import RequestContext
from app.schemas.catalog import ImageIn, ProductCreate, ProductFilters, ProductOut, ProductUpdate, VariantIn, VariantUpdate
from app.schemas.common import Message, Page, PageParams, make_page, page_params
from app.services.catalog_service import ProductService
from app.core.config import settings

router = APIRouter(prefix="/products", tags=["Products"])


def filters(
    q: str | None = Query(None, max_length=100, description="Search name, SKU, description"),
    category_id: uuid.UUID | None = None,
    category_slug: str | None = None,
    min_price: Decimal | None = Query(None, ge=0),
    max_price: Decimal | None = Query(None, ge=0),
    status_: Literal["draft", "active", "archived"] | None = Query(None, alias="status"),
    in_stock: bool | None = None,
    featured: bool | None = None,
    sort: Literal["newest", "price_asc", "price_desc", "name", "rating", "oldest"] = "newest",
) -> ProductFilters:
    return ProductFilters(q=q, category_id=category_id, category_slug=category_slug, min_price=min_price, max_price=max_price,
                          status=status_, in_stock=in_stock, featured=featured, sort=sort)


@router.get("", response_model=Page[ProductOut])
def list_products(f: ProductFilters = Depends(filters), params: PageParams = Depends(page_params),
                  ctx: RequestContext = Depends(get_optional_ctx)):
    """Storefront visitors/customers see active products; staff with products:read also see drafts/archived."""
    items, total = ProductService(ctx).list(f, params)
    return make_page(items, total, params)


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(data: ProductCreate, ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    return ProductService(ctx).create(data)


@router.get("/slug/{slug}", response_model=ProductOut)
def get_product_by_slug(slug: str, ctx: RequestContext = Depends(get_optional_ctx)):
    return ProductService(ctx).get_by_slug(slug)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: uuid.UUID, ctx: RequestContext = Depends(get_optional_ctx)):
    return ProductService(ctx).get(product_id)


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(product_id: uuid.UUID, data: ProductUpdate, ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    return ProductService(ctx).update(product_id, data)


@router.delete("/{product_id}", response_model=Message)
def delete_product(product_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    ProductService(ctx).delete(product_id)
    return Message(message="Product deleted")


@router.post("/{product_id}/images", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def upload_image(product_id: uuid.UUID, file: UploadFile = File(...), ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    """Multipart upload. Size-limited and content-sniffed; the client filename/content-type are never trusted."""
    content = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    from fastapi.concurrency import run_in_threadpool

    return await run_in_threadpool(ProductService(ctx).add_image, product_id, content=content)


@router.post("/{product_id}/images/url", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def add_image_url(product_id: uuid.UUID, data: ImageIn, ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    return ProductService(ctx).add_image(product_id, url=data.url, alt=data.alt)


@router.delete("/{product_id}/images/{image_id}", response_model=ProductOut)
def delete_image(product_id: uuid.UUID, image_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    return ProductService(ctx).delete_image(product_id, image_id)


@router.post("/{product_id}/variants", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def add_variant(product_id: uuid.UUID, data: VariantIn, ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    return ProductService(ctx).add_variant(product_id, data)


@router.patch("/{product_id}/variants/{variant_id}", response_model=ProductOut)
def update_variant(product_id: uuid.UUID, variant_id: uuid.UUID, data: VariantUpdate,
                   ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    return ProductService(ctx).update_variant(product_id, variant_id, data)


@router.delete("/{product_id}/variants/{variant_id}", response_model=ProductOut)
def delete_variant(product_id: uuid.UUID, variant_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(PRODUCTS_WRITE))):
    return ProductService(ctx).delete_variant(product_id, variant_id)
