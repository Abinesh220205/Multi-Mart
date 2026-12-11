import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header, Query, status

from app.api.deps import get_ctx, require_customer, require_permission
from app.core.permissions import ORDERS_ASSIGN, ORDERS_UPDATE
from app.core.tenant import RequestContext
from app.schemas.commerce import (
    OrderAssign,
    OrderCancel,
    OrderCreate,
    OrderDetail,
    OrderStatusUpdate,
    OrderSummary,
    ReturnRequest,
)
from app.schemas.common import Page, PageParams, make_page, page_params
from app.services.order_service import OrderService

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("", response_model=OrderDetail, status_code=status.HTTP_201_CREATED)
def create_order(data: OrderCreate, idempotency_key: str | None = Header(default=None, max_length=80),
                 ctx: RequestContext = Depends(require_customer)):
    """Checkout from the server-side cart. Prices/totals are recomputed here; send an `Idempotency-Key` to make retries safe."""
    return OrderService(ctx).create_order(data, idempotency_key)


@router.get("", response_model=Page[OrderSummary])
def list_orders(
    status_: str | None = Query(None, alias="status"),
    payment_status: str | None = None,
    q: str | None = Query(None, max_length=100),
    assigned_to: uuid.UUID | None = None,
    customer_id: uuid.UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort: str = Query("newest", pattern="^(newest|oldest|total_desc|total_asc)$"),
    params: PageParams = Depends(page_params),
    ctx: RequestContext = Depends(get_ctx),
):
    """Customers see their own orders; staff see all (orders:read) or only assigned ones (orders:read_assigned)."""
    items, total = OrderService(ctx).list(params, status=status_, payment_status=payment_status, q=q, assigned_to=assigned_to,
                                          date_from=date_from, date_to=date_to, sort=sort, customer_id=customer_id)
    return make_page(items, total, params)


@router.get("/{order_id}", response_model=OrderDetail)
def get_order(order_id: uuid.UUID, ctx: RequestContext = Depends(get_ctx)):
    return OrderService(ctx).get(order_id)


@router.get("/{order_id}/tracking")
def track_order(order_id: uuid.UUID, ctx: RequestContext = Depends(get_ctx)):
    return OrderService(ctx).tracking(order_id)


@router.patch("/{order_id}/status", response_model=OrderDetail)
def update_status(order_id: uuid.UUID, data: OrderStatusUpdate, ctx: RequestContext = Depends(require_permission(ORDERS_UPDATE))):
    return OrderService(ctx).update_status(order_id, data)


@router.patch("/{order_id}/assign", response_model=OrderDetail)
def assign_order(order_id: uuid.UUID, data: OrderAssign, ctx: RequestContext = Depends(require_permission(ORDERS_ASSIGN))):
    return OrderService(ctx).assign(order_id, data.user_id)


@router.post("/{order_id}/cancel", response_model=OrderDetail)
def cancel_order(order_id: uuid.UUID, data: OrderCancel, ctx: RequestContext = Depends(require_customer)):
    return OrderService(ctx).customer_cancel(order_id, data.reason)


@router.post("/{order_id}/return", response_model=OrderDetail)
def request_return(order_id: uuid.UUID, data: ReturnRequest, ctx: RequestContext = Depends(require_customer)):
    return OrderService(ctx).request_return(order_id, data.reason)
