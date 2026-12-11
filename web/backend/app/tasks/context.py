"""Background-job helpers that preserve tenant context.

A job never reuses the request's DB session. ``run_in_tenant`` opens a fresh session, binds it to the tenant id
the job was scheduled for (so the automatic tenant filter applies) and commits/rolls back on its own.
"""
from __future__ import annotations

import logging
import uuid
from contextlib import contextmanager
from typing import Any, Callable, Iterator

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.tenant import bind_tenant, current_tenant_var

logger = logging.getLogger(__name__)


@contextmanager
def tenant_session(tenant_id: uuid.UUID) -> Iterator[Session]:
    db = SessionLocal()
    bind_tenant(db, tenant_id)
    token = current_tenant_var.set(tenant_id)
    try:
        yield db
    finally:
        current_tenant_var.reset(token)
        db.close()


def run_in_tenant(tenant_id: uuid.UUID, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Run ``fn(db, tenant_id, *args, **kwargs)`` inside the tenant's context. Errors are logged, never raised."""
    with tenant_session(tenant_id) as db:
        try:
            result = fn(db, tenant_id, *args, **kwargs)
            db.commit()
            return result
        except Exception:  # noqa: BLE001 - background jobs must not crash the worker
            db.rollback()
            logger.exception("Background job %s failed for tenant %s", getattr(fn, "__name__", fn), tenant_id)
            return None
