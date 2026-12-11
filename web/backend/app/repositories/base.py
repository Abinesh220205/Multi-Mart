"""Generic tenant-aware repository.

Every query built here carries an explicit ``tenant_id`` predicate *in addition to* the automatic session-level
filter installed in core/tenant.py (defence in depth).  Records of other tenants are therefore indistinguishable
from non-existent ones and surface as 404.
"""
from __future__ import annotations

import uuid
from typing import Any, Generic, Sequence, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.schemas.common import PageParams

T = TypeVar("T")


class TenantRepository(Generic[T]):
    model: type[T]
    label = "Resource"

    def __init__(self, db: Session, tenant_id: uuid.UUID):
        self.db = db
        self.tenant_id = tenant_id

    # ---- query builders
    def query(self, *, include_deleted: bool = False) -> Select:
        stmt = select(self.model).where(self.model.tenant_id == self.tenant_id)  # type: ignore[attr-defined]
        if not include_deleted and hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[attr-defined]
        return stmt

    # ---- reads
    def get(
        self, obj_id: uuid.UUID, *, for_update: bool = False, options: Sequence[Any] = (), include_deleted: bool = False
    ) -> T | None:
        stmt = self.query(include_deleted=include_deleted).where(self.model.id == obj_id)  # type: ignore[attr-defined]
        if options:
            stmt = stmt.options(*options)
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalars(stmt).unique().first()

    def get_or_404(self, obj_id: uuid.UUID, **kwargs: Any) -> T:
        obj = self.get(obj_id, **kwargs)
        if obj is None:
            raise NotFound(f"{self.label} not found", code=f"{self.label.lower().replace(' ', '_')}_not_found")
        return obj

    def list_all(self, stmt: Select | None = None) -> list[T]:
        return list(self.db.scalars(stmt if stmt is not None else self.query()).unique().all())

    def paginate(self, stmt: Select, params: PageParams) -> tuple[list[T], int]:
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.scalars(stmt.limit(params.page_size).offset(params.offset)).unique().all()
        return list(rows), int(total)

    def count(self, *where: Any) -> int:
        stmt = select(func.count()).select_from(self.model).where(self.model.tenant_id == self.tenant_id)  # type: ignore[attr-defined]
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[attr-defined]
        for clause in where:
            stmt = stmt.where(clause)
        return int(self.db.scalar(stmt) or 0)

    # ---- writes (no commit: the service owns the transaction)
    def add(self, obj: T) -> T:
        obj.tenant_id = self.tenant_id  # type: ignore[attr-defined]  # never trust caller-provided tenant
        self.db.add(obj)
        return obj

    def delete(self, obj: T) -> None:
        self.db.delete(obj)
