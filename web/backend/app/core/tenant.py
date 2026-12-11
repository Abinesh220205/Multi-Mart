"""Centralised tenant context.

Isolation is enforced in three independent layers:
  1. ``do_orm_execute`` listener: every SELECT on a TenantScoped model gets ``tenant_id = <bound tenant>``
     appended automatically.  A session with *no* tenant bound and not explicitly unscoped sees nothing
     (fail closed).
  2. ``before_flush`` listener: new rows get ``tenant_id`` stamped from the context; rows carrying a different
     tenant id, or attempts to change ``tenant_id``, raise ``CrossTenantViolation``.
  3. Repositories additionally add an explicit ``tenant_id == ctx.tenant_id`` predicate.

The tenant is stored on the SQLAlchemy ``Session.info`` (not only in a ContextVar) because FastAPI runs sync
dependencies and endpoints on different worker threads, which do not share ContextVar mutations.
"""
from __future__ import annotations

import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Iterator

from sqlalchemy import event, inspect
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from app.core.database import TenantScoped
from app.core.errors import BadRequest, CrossTenantViolation, Forbidden, TenantContextError

if TYPE_CHECKING:  # pragma: no cover
    from app.models.customer import Customer
    from app.models.tenant import Tenant, TenantMember
    from app.models.user import User

TENANT_KEY = "tenant_id"
UNSCOPED_KEY = "unscoped"
_NO_TENANT = uuid.UUID(int=0)

# Used by background jobs / logging to know which tenant a piece of work belongs to.
current_tenant_var: ContextVar[uuid.UUID | None] = ContextVar("current_tenant", default=None)


def bind_tenant(session: Session, tenant_id: uuid.UUID) -> None:
    session.info[TENANT_KEY] = tenant_id
    session.info.pop(UNSCOPED_KEY, None)


def bind_unscoped(session: Session) -> None:
    """Platform-level access (super admin routes, auth, webhooks resolution). Callers must filter explicitly."""
    session.info.pop(TENANT_KEY, None)
    session.info[UNSCOPED_KEY] = True


@contextmanager
def unscoped(session: Session) -> Iterator[None]:
    previous = session.info.get(UNSCOPED_KEY)
    session.info[UNSCOPED_KEY] = True
    try:
        yield
    finally:
        if previous:
            session.info[UNSCOPED_KEY] = previous
        else:
            session.info.pop(UNSCOPED_KEY, None)


@event.listens_for(Session, "do_orm_execute")
def _apply_tenant_filter(state: ORMExecuteState) -> None:
    if not state.is_select or state.is_column_load:
        return
    session = state.session
    if session.info.get(UNSCOPED_KEY):
        return
    tenant_id = session.info.get(TENANT_KEY) or _NO_TENANT
    state.statement = state.statement.options(
        with_loader_criteria(
            TenantScoped,
            lambda cls: cls.tenant_id == tenant_id,
            include_aliases=True,
        )
    )


@event.listens_for(Session, "before_flush")
def _enforce_tenant_on_write(session: Session, flush_context: Any, instances: Any) -> None:
    unscoped_mode = bool(session.info.get(UNSCOPED_KEY))
    tenant_id = session.info.get(TENANT_KEY)

    for obj in session.new:
        if not isinstance(obj, TenantScoped):
            continue
        if obj.tenant_id is None:
            if tenant_id is None:
                raise TenantContextError(f"No tenant bound while inserting {type(obj).__name__}")
            obj.tenant_id = tenant_id
        elif not unscoped_mode and tenant_id is not None and obj.tenant_id != tenant_id:
            raise CrossTenantViolation(f"{type(obj).__name__} belongs to another tenant")

    for obj in list(session.dirty) + list(session.deleted):
        if not isinstance(obj, TenantScoped):
            continue
        if obj in session.dirty:
            hist = inspect(obj).attrs.tenant_id.history
            if hist.has_changes() and hist.deleted:
                raise CrossTenantViolation("tenant_id is immutable")
        if not unscoped_mode and tenant_id is not None and obj.tenant_id != tenant_id:
            raise CrossTenantViolation(f"{type(obj).__name__} belongs to another tenant")


@dataclass
class RequestContext:
    """Everything an endpoint/service needs to know about *who* is acting and *for which tenant*."""

    db: Session
    tenant: "Tenant | None" = None
    user: "User | None" = None
    role: str | None = None  # super_admin | owner | staff | customer | None (anonymous storefront visitor)
    permissions: frozenset[str] = frozenset()
    member: "TenantMember | None" = None
    customer: "Customer | None" = None
    ip: str | None = None
    request_id: str | None = None
    background: Any = None  # fastapi BackgroundTasks
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def tenant_id(self) -> uuid.UUID:
        if self.tenant is None:
            raise BadRequest("A store context is required for this request", code="tenant_required")
        return self.tenant.id

    @property
    def is_staff_side(self) -> bool:
        return self.role in ("owner", "staff", "super_admin")

    def has(self, permission: str) -> bool:
        if self.role == "super_admin":
            return True
        if self.role == "owner":
            return True
        if permission in self.permissions:
            return True
        # holding "orders:read" (all orders) implies the narrower "orders:read_assigned"
        return permission == "orders:read_assigned" and "orders:read" in self.permissions

    def require(self, permission: str) -> None:
        if not self.has(permission):
            raise Forbidden(f"Missing permission: {permission}", code="permission_denied")

    def defer(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        """Schedule a background job that re-enters this tenant's context in its own DB session."""
        from app.tasks.context import run_in_tenant

        tenant_id = self.tenant_id
        if self.background is not None:
            self.background.add_task(run_in_tenant, tenant_id, fn, *args, **kwargs)
        else:  # no request scope (scripts/tests): run inline
            run_in_tenant(tenant_id, fn, *args, **kwargs)
