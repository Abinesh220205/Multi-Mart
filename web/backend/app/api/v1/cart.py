import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import require_customer
from app.core.tenant import RequestContext
from app.schemas.commerce import CartItemAdd, CartItemUpdate, CartOut, CouponApply
from app.services.cart_service import CartService

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get("", response_model=CartOut)
def view_cart(ctx: RequestContext = Depends(require_customer)):
    """Totals (subtotal, discount, tax, shipping, total) are always computed on the server."""
    return CartService(ctx).view()


@router.delete("", response_model=CartOut)
def clear_cart(ctx: RequestContext = Depends(require_customer)):
    return CartService(ctx).clear()


@router.post("/items", response_model=CartOut, status_code=status.HTTP_201_CREATED)
def add_item(data: CartItemAdd, ctx: RequestContext = Depends(require_customer)):
    return CartService(ctx).add_item(data)


@router.patch("/items/{item_id}", response_model=CartOut)
def update_item(item_id: uuid.UUID, data: CartItemUpdate, ctx: RequestContext = Depends(require_customer)):
    return CartService(ctx).update_item(item_id, data.quantity)


@router.delete("/items/{item_id}", response_model=CartOut)
def remove_item(item_id: uuid.UUID, ctx: RequestContext = Depends(require_customer)):
    return CartService(ctx).remove_item(item_id)


@router.post("/coupon", response_model=CartOut)
def apply_coupon(data: CouponApply, ctx: RequestContext = Depends(require_customer)):
    return CartService(ctx).apply_coupon(data.code)


@router.delete("/coupon", response_model=CartOut)
def remove_coupon(ctx: RequestContext = Depends(require_customer)):
    return CartService(ctx).remove_coupon()
