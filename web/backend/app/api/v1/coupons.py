import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import require_permission
from app.core.permissions import COUPONS_MANAGE
from app.core.tenant import RequestContext
from app.schemas.commerce import CouponCreate, CouponOut, CouponUpdate
from app.schemas.common import Message
from app.services.coupon_service import CouponService

router = APIRouter(prefix="/coupons", tags=["Coupons"])


@router.get("", response_model=list[CouponOut])
def list_coupons(ctx: RequestContext = Depends(require_permission(COUPONS_MANAGE))):
    return CouponService(ctx).list()


@router.post("", response_model=CouponOut, status_code=status.HTTP_201_CREATED)
def create_coupon(data: CouponCreate, ctx: RequestContext = Depends(require_permission(COUPONS_MANAGE))):
    return CouponService(ctx).create(data)


@router.get("/{coupon_id}", response_model=CouponOut)
def get_coupon(coupon_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(COUPONS_MANAGE))):
    return CouponService(ctx).get(coupon_id)


@router.patch("/{coupon_id}", response_model=CouponOut)
def update_coupon(coupon_id: uuid.UUID, data: CouponUpdate, ctx: RequestContext = Depends(require_permission(COUPONS_MANAGE))):
    return CouponService(ctx).update(coupon_id, data)


@router.delete("/{coupon_id}", response_model=Message)
def delete_coupon(coupon_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(COUPONS_MANAGE))):
    CouponService(ctx).delete(coupon_id)
    return Message(message="Coupon deleted")
