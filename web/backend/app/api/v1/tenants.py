import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_public_ctx, get_user_ctx, require_permission, require_tenant_member
from app.core.permissions import AUDIT_READ, EMPLOYEES_MANAGE, SETTINGS_MANAGE
from app.core.database import get_db
from app.core.tenant import RequestContext, unscoped
from app.models.tenant import Tenant
from app.schemas.common import Message, Page, PageParams, make_page, page_params
from app.schemas.tenant import (
    AuditLogOut,
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
    PaymentSettingsIn,
    PaymentSettingsOut,
    PublicTenantOut,
    TenantCreate,
    TenantOut,
    TenantUpdate,
)
from app.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants", tags=["Tenants"])


@router.post("", response_model=TenantOut, status_code=status.HTTP_201_CREATED)
def create_store(data: TenantCreate, ctx: RequestContext = Depends(get_user_ctx)):
    """Create the caller's store. The caller becomes its owner; the store starts in `pending` until approved."""
    return TenantService(ctx).create_store(data)


@router.get("/public", response_model=PublicTenantOut)
def public_store(ctx: RequestContext = Depends(get_public_ctx)):
    """Public storefront profile of the store identified by host / X-Tenant-Slug."""
    return _public(ctx.tenant)


def _public(t: Tenant) -> PublicTenantOut:
    out = PublicTenantOut.model_validate(t)
    ps = t.payment_settings or {}
    out.payment_methods = [m for m, key in (("razorpay", "razorpay_enabled"), ("cod", "cod_enabled")) if ps.get(key, True)]
    return out


@router.get("/directory", response_model=list[PublicTenantOut])
def store_directory(db: Session = Depends(get_db), limit: int = Query(24, ge=1, le=100)):
    """Public list of active stores for the platform landing page (no tenant context, no private fields)."""
    with unscoped(db):
        rows = db.scalars(
            select(Tenant).where(Tenant.status == "active", Tenant.deleted_at.is_(None)).order_by(Tenant.name).limit(limit)
        ).all()
        return [_public(r) for r in rows]


@router.get("/me", response_model=TenantOut)
def my_store(ctx: RequestContext = Depends(require_tenant_member)):
    return ctx.tenant


@router.patch("/me", response_model=TenantOut)
def update_my_store(data: TenantUpdate, ctx: RequestContext = Depends(require_permission(SETTINGS_MANAGE))):
    return TenantService(ctx).update_profile(data)


@router.get("/me/payment-settings", response_model=PaymentSettingsOut)
def get_payment_settings(ctx: RequestContext = Depends(require_permission(SETTINGS_MANAGE))):
    return TenantService(ctx).payment_settings_out()


@router.put("/me/payment-settings", response_model=PaymentSettingsOut)
def update_payment_settings(data: PaymentSettingsIn, ctx: RequestContext = Depends(require_permission(SETTINGS_MANAGE))):
    return TenantService(ctx).update_payment_settings(data)


@router.get("/me/employees", response_model=list[EmployeeOut])
def list_employees(ctx: RequestContext = Depends(require_permission(EMPLOYEES_MANAGE))):
    return TenantService(ctx).list_employees()


@router.post("/me/employees", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(data: EmployeeCreate, ctx: RequestContext = Depends(require_permission(EMPLOYEES_MANAGE))):
    return TenantService(ctx).create_employee(data)


@router.patch("/me/employees/{member_id}", response_model=EmployeeOut)
def update_employee(member_id: uuid.UUID, data: EmployeeUpdate, ctx: RequestContext = Depends(require_permission(EMPLOYEES_MANAGE))):
    return TenantService(ctx).update_employee(member_id, data)


@router.delete("/me/employees/{member_id}", response_model=Message)
def remove_employee(member_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(EMPLOYEES_MANAGE))):
    TenantService(ctx).remove_employee(member_id)
    return Message(message="Employee deactivated")


@router.get("/me/audit-logs", response_model=Page[AuditLogOut])
def audit_logs(action: str | None = Query(None), params: PageParams = Depends(page_params),
               ctx: RequestContext = Depends(require_permission(AUDIT_READ))):
    rows, total = TenantService(ctx).audit_logs(params, action)
    return make_page([AuditLogOut.model_validate(r) for r in rows], total, params)

