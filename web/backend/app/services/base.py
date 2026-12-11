from __future__ import annotations

import uuid
from typing import Any

from app.core.tenant import RequestContext
from app.models.audit import AuditLog


class BaseService:
    def __init__(self, ctx: RequestContext, tenant_id: uuid.UUID | None = None):
        self.ctx = ctx
        self.db = ctx.db
        self._tenant_id = tenant_id

    @property
    def tenant_id(self) -> uuid.UUID:
        return self._tenant_id or self.ctx.tenant_id

    def audit(
        self,
        action: str,
        entity_type: str | None = None,
        entity_id: Any = None,
        changes: dict | None = None,
        *,
        tenant_id: uuid.UUID | None = None,
    ) -> None:
        """Append an audit record in the caller's transaction (committed together with the change)."""
        if tenant_id is None:
            tenant_id = self._tenant_id or (self.ctx.tenant.id if self.ctx.tenant else None)
        self.db.add(
            AuditLog(
                tenant_id=tenant_id,
                user_id=self.ctx.user.id if self.ctx.user else None,
                action=action,
                entity_type=entity_type,
                entity_id=str(entity_id) if entity_id is not None else None,
                changes=_jsonable(changes or {}),
                ip=self.ctx.ip,
                request_id=self.ctx.request_id,
            )
        )


def _jsonable(value: Any) -> Any:
    from datetime import date, datetime
    from decimal import Decimal

    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value
