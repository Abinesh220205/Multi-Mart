import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import require_customer, require_permission
from app.core.permissions import CUSTOMERS_MANAGE, CUSTOMERS_READ
from app.core.tenant import RequestContext
from app.schemas.catalog import ProductOut
from app.schemas.commerce import (
    AddressIn,
    AddressOut,
    AddressUpdate,
    CustomerDetail,
    CustomerOut,
    CustomerSelfUpdate,
    CustomerUpdate,
)
from app.schemas.common import Message, Page, PageParams, make_page, page_params
from app.services.catalog_service import ProductService
from app.services.customer_service import CustomerService

router = APIRouter(tags=["Customers"])


# ---------------------------------------------------------------- customer self-service (declared before /{customer_id})
@router.get("/customers/me", response_model=CustomerOut)
def my_profile(ctx: RequestContext = Depends(require_customer)):
    return ctx.customer


@router.patch("/customers/me", response_model=CustomerOut)
def update_my_profile(data: CustomerSelfUpdate, ctx: RequestContext = Depends(require_customer)):
    return CustomerService(ctx).update_me(data)


@router.get("/customers/me/addresses", response_model=list[AddressOut])
def my_addresses(ctx: RequestContext = Depends(require_customer)):
    return CustomerService(ctx).list_addresses()


@router.post("/customers/me/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def add_address(data: AddressIn, ctx: RequestContext = Depends(require_customer)):
    return CustomerService(ctx).add_address(data)


@router.patch("/customers/me/addresses/{address_id}", response_model=AddressOut)
def update_address(address_id: uuid.UUID, data: AddressUpdate, ctx: RequestContext = Depends(require_customer)):
    return CustomerService(ctx).update_address(address_id, data)


@router.delete("/customers/me/addresses/{address_id}", response_model=Message)
def delete_address(address_id: uuid.UUID, ctx: RequestContext = Depends(require_customer)):
    CustomerService(ctx).delete_address(address_id)
    return Message(message="Address deleted")


# ---------------------------------------------------------------- wishlist
@router.get("/wishlist", response_model=list[ProductOut])
def wishlist(ctx: RequestContext = Depends(require_customer)):
    products = CustomerService(ctx).wishlist_products()
    return [ProductService(ctx).one(p) for p in products]


@router.post("/wishlist/{product_id}", response_model=Message, status_code=status.HTTP_201_CREATED)
def wishlist_add(product_id: uuid.UUID, ctx: RequestContext = Depends(require_customer)):
    CustomerService(ctx).wishlist_add(product_id)
    return Message(message="Added to wishlist")


@router.delete("/wishlist/{product_id}", response_model=Message)
def wishlist_remove(product_id: uuid.UUID, ctx: RequestContext = Depends(require_customer)):
    CustomerService(ctx).wishlist_remove(product_id)
    return Message(message="Removed from wishlist")


# ---------------------------------------------------------------- store-side customer management
@router.get("/customers", response_model=Page[CustomerOut])
def list_customers(q: str | None = Query(None, max_length=100), status_: str | None = Query(None, alias="status", pattern="^(active|blocked)$"),
                   sort: str = Query("newest", pattern="^(newest|oldest|name)$"), params: PageParams = Depends(page_params),
                   ctx: RequestContext = Depends(require_permission(CUSTOMERS_READ))):
    rows, total = CustomerService(ctx).search(q, status_, sort, params)
    return make_page([CustomerOut.model_validate(c) for c in rows], total, params)


@router.get("/customers/{customer_id}", response_model=CustomerDetail)
def get_customer(customer_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(CUSTOMERS_READ))):
    return CustomerService(ctx).detail(customer_id)


@router.patch("/customers/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: uuid.UUID, data: CustomerUpdate, ctx: RequestContext = Depends(require_permission(CUSTOMERS_MANAGE))):
    return CustomerService(ctx).update(customer_id, data)

