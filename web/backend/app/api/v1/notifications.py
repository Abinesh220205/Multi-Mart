import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update

from app.api.deps import get_ctx
from app.core.errors import Forbidden, NotFound
from app.core.tenant import RequestContext
from app.models.notification import Notification
from app.schemas.commerce import NotificationOut
from app.schemas.common import Message, Page, PageParams, make_page, page_params

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _mine(ctx: RequestContext):
    if ctx.tenant is None or ctx.user is None:
        raise Forbidden("Store context required", code="tenant_required")
    return Notification.tenant_id == ctx.tenant.id, Notification.user_id == ctx.user.id


@router.get("", response_model=Page[NotificationOut])
def list_notifications(unread: bool = Query(False), params: PageParams = Depends(page_params), ctx: RequestContext = Depends(get_ctx)):
    where = _mine(ctx)
    stmt = select(Notification).where(*where)
    if unread:
        stmt = stmt.where(Notification.is_read.is_(False))
    total = ctx.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = ctx.db.scalars(stmt.order_by(Notification.created_at.desc(), Notification.id).limit(params.page_size).offset(params.offset)).all()
    return make_page([NotificationOut.model_validate(r) for r in rows], int(total), params)


@router.get("/unread-count")
def unread_count(ctx: RequestContext = Depends(get_ctx)):
    n = ctx.db.scalar(select(func.count()).select_from(Notification).where(*_mine(ctx), Notification.is_read.is_(False))) or 0
    return {"count": int(n)}


@router.post("/read-all", response_model=Message)
def read_all(ctx: RequestContext = Depends(get_ctx)):
    ctx.db.execute(update(Notification).where(*_mine(ctx), Notification.is_read.is_(False)).values(is_read=True))
    ctx.db.commit()
    return Message(message="All notifications marked as read")


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: uuid.UUID, ctx: RequestContext = Depends(get_ctx)):
    n = ctx.db.scalars(select(Notification).where(*_mine(ctx), Notification.id == notification_id)).first()
    if n is None:
        raise NotFound("Notification not found", code="notification_not_found")
    n.is_read = True
    ctx.db.commit()
    return n
