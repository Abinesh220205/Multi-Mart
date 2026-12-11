import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_ctx, require_customer, require_permission
from app.core.database import get_db
from app.core.errors import NotFound
from app.core.permissions import ORDERS_REFUND
from app.core.tenant import RequestContext, bind_tenant
from app.middleware.request import client_ip
from app.models.tenant import Tenant
from app.schemas.commerce import (
    MockPayRequest,
    OrderDetail,
    PaymentCreateRequest,
    PaymentOrderOut,
    PaymentOut,
    PaymentVerifyRequest,
    RefundRequest,
)
from app.schemas.common import Page, PageParams, make_page, page_params
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/create-order", response_model=PaymentOrderOut)
def create_payment_order(data: PaymentCreateRequest, ctx: RequestContext = Depends(require_customer)):
    """Creates (or reuses) the Razorpay order for one of the caller's pending orders."""
    return PaymentService(ctx).create_payment_order(data.order_id)


@router.post("/verify", response_model=OrderDetail)
def verify_payment(data: PaymentVerifyRequest, ctx: RequestContext = Depends(require_customer)):
    """Verifies the signature AND confirms the capture with the gateway before the order is marked paid."""
    order = PaymentService(ctx).verify(data)
    return OrderService(ctx).get(order.id)


@router.post("/mock/pay")
def mock_pay(data: MockPayRequest, ctx: RequestContext = Depends(require_customer)):
    """Local-development stand-in for Razorpay Checkout (only works while the mock gateway is active)."""
    return PaymentService(ctx).mock_pay(data.provider_order_id, data.fail)


@router.post("/webhook/{tenant_slug}")
async def razorpay_webhook(tenant_slug: str, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                           x_razorpay_signature: str = Header(default=""), x_razorpay_event_id: str | None = Header(default=None)):
    """Public endpoint called by Razorpay. The tenant comes from the URL; authenticity from the HMAC signature."""
    tenant = db.scalars(select(Tenant).where(Tenant.slug == tenant_slug.lower(), Tenant.deleted_at.is_(None))).first()
    if tenant is None:
        raise NotFound("Store not found", code="store_not_found")
    bind_tenant(db, tenant.id)
    ctx = RequestContext(db=db, tenant=tenant, role="system", ip=client_ip(request), background=background,
                         request_id=getattr(request.state, "request_id", None))
    body = await request.body()
    result = await run_in_threadpool(PaymentService(ctx).handle_webhook, body, x_razorpay_signature, x_razorpay_event_id)
    return {"status": result}


@router.get("", response_model=Page[PaymentOut])
def payment_history(order_id: uuid.UUID | None = None, status_: str | None = Query(None, alias="status"),
                    params: PageParams = Depends(page_params), ctx: RequestContext = Depends(get_ctx)):
    rows, total = PaymentService(ctx).history(params, order_id, status_)
    return make_page([PaymentOut.model_validate(p) for p in rows], total, params)


@router.post("/orders/{order_id}/refund", response_model=PaymentOut)
def refund_order(order_id: uuid.UUID, data: RefundRequest, ctx: RequestContext = Depends(require_permission(ORDERS_REFUND))):
    return PaymentOut.model_validate(PaymentService(ctx).refund(order_id, data))

