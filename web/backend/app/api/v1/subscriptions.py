from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import require_owner
from app.core.errors import NotFound
from app.core.tenant import RequestContext, unscoped
from app.models.subscription import SubscriptionPayment, SubscriptionPlan
from app.schemas.platform import PlanOut, SubscribeRequest, SubscriptionOut, SubscriptionPaymentOut
from app.services.subscription_service import SubscriptionService
from app.core.database import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


@router.get("/plans", response_model=list[PlanOut])
def public_plans(db: Session = Depends(get_db)):
    """Public price list shown on the signup page."""
    return list(db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.is_active.is_(True)).order_by(SubscriptionPlan.price_monthly)).all())


@router.get("/me", response_model=SubscriptionOut)
def my_subscription(ctx: RequestContext = Depends(require_owner)):
    svc = SubscriptionService(ctx)
    sub = svc.get_subscription()
    if sub is None:
        raise NotFound("Subscription not found", code="subscription_not_found")
    return svc.to_out(sub, ctx.tenant.name if ctx.tenant else None, with_usage=True)


@router.post("/me", response_model=SubscriptionOut)
def change_plan(data: SubscribeRequest, ctx: RequestContext = Depends(require_owner)):
    """Switch plan. Paid plans create a pending invoice that the platform admin marks as paid."""
    svc = SubscriptionService(ctx)
    sub, _ = svc.subscribe(data)
    return svc.to_out(sub, ctx.tenant.name if ctx.tenant else None, with_usage=True)


@router.get("/me/payments", response_model=list[SubscriptionPaymentOut])
def my_payments(ctx: RequestContext = Depends(require_owner)):
    with unscoped(ctx.db):
        rows = ctx.db.scalars(
            select(SubscriptionPayment).where(SubscriptionPayment.tenant_id == ctx.tenant_id).order_by(SubscriptionPayment.created_at.desc())
        ).all()
    return [SubscriptionPaymentOut.model_validate(r) for r in rows]

