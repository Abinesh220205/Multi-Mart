"""Authentication, tenant resolution and authorisation dependencies.

Tenant resolution rules (never trusts tenant_id from request bodies/queries/paths):
  * anonymous storefront visitor  -> tenant from host / X-Tenant-Slug (must be ACTIVE)
  * customer                      -> tenant from host / X-Tenant-Slug AND must equal the token's tenant
  * owner / staff                 -> tenant from their active membership (a conflicting hint => 403)
  * super admin                   -> no tenant, unless an explicit hint is given (support access)
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import BackgroundTasks, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import BadRequest, Forbidden, NotFound, Unauthorized
from app.core.kv import kv
from app.core.security import decode_access_token
from app.core.tenant import RequestContext, bind_tenant, bind_unscoped, unscoped
from app.middleware.request import client_ip
from app.models.customer import Customer
from app.models.tenant import Tenant, TenantMember
from app.models.user import User

bearer = HTTPBearer(auto_error=False)


def _lookup_tenant(db: Session, hint: tuple[str, str]) -> Tenant:
    kind, value = hint
    column = Tenant.slug if kind == "slug" else Tenant.custom_domain
    tenant = db.scalars(select(Tenant).where(column == value, Tenant.deleted_at.is_(None))).first()
    if tenant is None:
        raise NotFound("Store not found", code="store_not_found")
    return tenant


def _require_open(tenant: Tenant) -> None:
    if tenant.status == "suspended":
        raise Forbidden("This store has been suspended", code="tenant_suspended")
    if tenant.status != "active":
        raise NotFound("Store not found", code="store_not_found")  # pending stores are invisible to the public


def _authenticate(db: Session, creds: HTTPAuthorizationCredentials | None, required: bool) -> tuple[User | None, dict[str, Any]]:
    if creds is None:
        if required:
            raise Unauthorized()
        return None, {}
    claims = decode_access_token(creds.credentials)
    if kv.exists(f"deny:{claims['jti']}"):
        raise Unauthorized("Token has been revoked", code="token_revoked")
    try:
        user_id = uuid.UUID(claims["sub"])
    except ValueError:
        raise Unauthorized("Invalid token", code="invalid_token")
    with unscoped(db):
        user = db.scalars(select(User).where(User.id == user_id, User.deleted_at.is_(None))).first()
    if user is None:
        raise Unauthorized("Invalid token", code="invalid_token")
    if not user.is_active:
        raise Forbidden("This account has been suspended", code="account_suspended")
    if claims.get("typ") != user.account_type:
        raise Unauthorized("Invalid token", code="invalid_token")
    return user, claims


def build_context(request: Request, db: Session, creds: HTTPAuthorizationCredentials | None, background: BackgroundTasks,
                  *, auth_required: bool) -> RequestContext:
    user, claims = _authenticate(db, creds, auth_required)
    hint = getattr(request.state, "tenant_hint", None)
    ctx = RequestContext(db=db, user=user, ip=client_ip(request), request_id=getattr(request.state, "request_id", None), background=background)

    if user is None:  # anonymous storefront visitor
        if hint is None:
            raise BadRequest("Store not specified (send the X-Tenant-Slug header)", code="tenant_required")
        tenant = _lookup_tenant(db, hint)
        _require_open(tenant)
        bind_tenant(db, tenant.id)
        ctx.tenant = tenant
        return ctx

    if user.account_type == "super_admin":
        ctx.role, ctx.permissions = "super_admin", frozenset()
        if hint is not None:
            ctx.tenant = _lookup_tenant(db, hint)
            bind_tenant(db, ctx.tenant.id)
        else:
            bind_unscoped(db)
        return ctx

    if user.account_type == "tenant_user":
        with unscoped(db):
            member = db.scalars(
                select(TenantMember).where(TenantMember.user_id == user.id, TenantMember.is_active.is_(True)).order_by(TenantMember.created_at)
            ).unique().first()
            tenant = db.get(Tenant, member.tenant_id) if member else None
        if member is None or tenant is None or tenant.deleted_at is not None:
            ctx.role = "none"  # registered owner who has not created a store yet
            return ctx
        if tenant.status == "suspended":
            raise Forbidden("This store has been suspended", code="tenant_suspended")
        if hint is not None:
            hinted = _lookup_tenant(db, hint)
            if hinted.id != tenant.id:
                raise Forbidden("You do not have access to this store", code="tenant_mismatch")
        bind_tenant(db, tenant.id)
        ctx.tenant, ctx.member, ctx.role = tenant, member, member.role.name
        ctx.permissions = frozenset({p.code for p in member.role.permissions} | set(member.extra_permissions or []))
        return ctx

    # customer
    if hint is None:
        raise BadRequest("Store not specified (send the X-Tenant-Slug header)", code="tenant_required")
    tenant = _lookup_tenant(db, hint)
    if str(tenant.id) != claims.get("tid"):
        raise Forbidden("This session belongs to a different store", code="tenant_mismatch")
    _require_open(tenant)
    bind_tenant(db, tenant.id)
    customer = db.scalars(select(Customer).where(Customer.tenant_id == tenant.id, Customer.user_id == user.id, Customer.deleted_at.is_(None))).first()
    if customer is None:
        raise Forbidden("Customer profile not found", code="customer_not_found")
    if customer.status != "active":
        raise Forbidden("Your account has been blocked by this store", code="account_blocked")
    ctx.tenant, ctx.customer, ctx.role = tenant, customer, "customer"
    return ctx


def get_ctx(request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
            creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> RequestContext:
    return build_context(request, db, creds, background, auth_required=True)


def get_optional_ctx(request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                     creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> RequestContext:
    return build_context(request, db, creds, background, auth_required=False)


def get_public_ctx(request: Request, background: BackgroundTasks, db: Session = Depends(get_db)) -> RequestContext:
    """Anonymous storefront context; any Authorization header is ignored."""
    return build_context(request, db, None, background, auth_required=False)


def get_user_ctx(ctx: RequestContext = Depends(get_ctx)) -> RequestContext:
    """Any authenticated user (store may or may not exist)."""
    return ctx


def require_tenant_member(ctx: RequestContext = Depends(get_ctx)) -> RequestContext:
    if ctx.role not in ("owner", "staff") or ctx.tenant is None:
        if ctx.role == "super_admin" and ctx.tenant is not None:
            return ctx
        raise Forbidden("Store staff access required", code="staff_required")
    return ctx


def require_permission(*permissions: str):
    def dependency(ctx: RequestContext = Depends(require_tenant_member)) -> RequestContext:
        for p in permissions:
            ctx.require(p)
        return ctx

    return dependency


def require_customer(ctx: RequestContext = Depends(get_ctx)) -> RequestContext:
    if ctx.role != "customer" or ctx.customer is None:
        raise Forbidden("Customer account required", code="customer_required")
    return ctx


def require_owner(ctx: RequestContext = Depends(require_tenant_member)) -> RequestContext:
    if ctx.role not in ("owner", "super_admin"):
        raise Forbidden("Store owner access required", code="owner_required")
    return ctx


def require_admin(request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                  creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> RequestContext:
    """Platform super admin; the session is deliberately unscoped (cross-tenant access is authorised here only)."""
    user, _ = _authenticate(db, creds, True)
    if user is None or user.account_type != "super_admin":
        raise Forbidden("Platform administrator access required", code="admin_required")
    bind_unscoped(db)
    return RequestContext(db=db, user=user, role="super_admin", ip=client_ip(request),
                          request_id=getattr(request.state, "request_id", None), background=background)


def access_token_info(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict[str, Any]:
    if creds is None:
        return {}
    try:
        return decode_access_token(creds.credentials)
    except Unauthorized:
        return {}
