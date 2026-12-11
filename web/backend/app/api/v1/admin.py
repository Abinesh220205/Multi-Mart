import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select

from app.api.deps import require_admin
from app.core.tenant import RequestContext
from app.models.audit import AuditLog
from app.schemas.common import Page, PageParams, make_page, page_params
from app.schemas.platform import (
    AdminTenantOut,
    AdminUserCreate,
    AdminUserOut,
    AdminUserUpdate,
    PlanCreate,
    PlanOut,
    PlanUpdate,
    PlatformSettingsIn,
    SubscriptionOut,
    SubscriptionPaymentOut,
    SubscriptionPaymentUpdate,
    TenantStatusUpdate,
)
from app.schemas.tenant import AuditLogOut
from app.services.admin_service import AdminService
from app.services.analytics_service import PlatformAnalyticsService
from app.services.subscription_service import SubscriptionService

router = APIRouter(prefix="/admin", tags=["Platform Admin"], dependencies=[Depends(require_admin)])


# NOTE: `require_admin` runs for every route in this router; the ctx is re-requested per handler (cached by FastAPI).
@router.get("/tenants", response_model=Page[AdminTenantOut])
def list_tenants(q: str | None = Query(None, max_length=100), status_: Literal["pending", "active", "suspended"] | None = Query(None, alias="status"),
                 params: PageParams = Depends(page_params), ctx: RequestContext = Depends(require_admin)):
    items, total = AdminService(ctx).list_tenants(q, status_, params)
    return make_page(items, total, params)


@router.get("/tenants/{tenant_id}", response_model=AdminTenantOut)
def get_tenant(tenant_id: uuid.UUID, ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).get_tenant(tenant_id)


@router.patch("/tenants/{tenant_id}/status", response_model=AdminTenantOut)
def set_tenant_status(tenant_id: uuid.UUID, data: TenantStatusUpdate, ctx: RequestContext = Depends(require_admin)):
    """Approve (`active`) or suspend (`suspended`) a store. Suspended stores lose storefront and dashboard access."""
    return AdminService(ctx).set_tenant_status(tenant_id, data)


@router.get("/analytics")
def platform_analytics(ctx: RequestContext = Depends(require_admin)):
    return PlatformAnalyticsService(ctx).overview()


@router.get("/plans", response_model=list[PlanOut])
def list_plans(ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).list_plans()


@router.post("/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(data: PlanCreate, ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).create_plan(data)


@router.patch("/plans/{plan_id}", response_model=PlanOut)
def update_plan(plan_id: uuid.UUID, data: PlanUpdate, ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).update_plan(plan_id, data)


@router.get("/subscriptions", response_model=Page[SubscriptionOut])
def list_subscriptions(status_: str | None = Query(None, alias="status"), params: PageParams = Depends(page_params),
                       ctx: RequestContext = Depends(require_admin)):
    rows, total = AdminService(ctx).list_subscriptions(params, status_)
    svc = SubscriptionService(ctx)
    return make_page([svc.to_out(sub, name) for sub, name in rows], total, params)


@router.get("/subscription-payments", response_model=Page[SubscriptionPaymentOut])
def list_subscription_payments(status_: str | None = Query(None, alias="status"), params: PageParams = Depends(page_params),
                               ctx: RequestContext = Depends(require_admin)):
    rows, total = AdminService(ctx).list_payments(params, status_)
    items = []
    for pay, name in rows:
        item = SubscriptionPaymentOut.model_validate(pay)
        item.tenant_name = name
        items.append(item)
    return make_page(items, total, params)


@router.patch("/subscription-payments/{payment_id}", response_model=SubscriptionPaymentOut)
def update_subscription_payment(payment_id: uuid.UUID, data: SubscriptionPaymentUpdate, ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).update_payment(payment_id, data)


@router.get("/users", response_model=Page[AdminUserOut])
def list_users(q: str | None = Query(None, max_length=100), account_type: Literal["super_admin", "tenant_user", "customer"] | None = None,
               params: PageParams = Depends(page_params), ctx: RequestContext = Depends(require_admin)):
    rows, total = AdminService(ctx).list_users(q, account_type, params)
    return make_page([AdminUserOut.model_validate(u) for u in rows], total, params)


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_admin_user(data: AdminUserCreate, ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).create_admin(data)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(user_id: uuid.UUID, data: AdminUserUpdate, ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).update_user(user_id, data)


@router.get("/settings")
def get_settings(ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).get_settings()


@router.put("/settings")
def update_settings(data: PlatformSettingsIn, ctx: RequestContext = Depends(require_admin)):
    return AdminService(ctx).update_settings(data.settings)


@router.get("/audit-logs", response_model=Page[AuditLogOut])
def audit_logs(tenant_id: uuid.UUID | None = None, params: PageParams = Depends(page_params), ctx: RequestContext = Depends(require_admin)):
    from sqlalchemy import func

    stmt = select(AuditLog)
    if tenant_id:
        stmt = stmt.where(AuditLog.tenant_id == tenant_id)
    stmt = stmt.order_by(AuditLog.created_at.desc(), AuditLog.id)
    total = ctx.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = ctx.db.scalars(stmt.limit(params.page_size).offset(params.offset)).all()
    return make_page([AuditLogOut.model_validate(r) for r in rows], int(total), params)
