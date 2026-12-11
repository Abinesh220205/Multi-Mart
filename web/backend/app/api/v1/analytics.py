from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_permission
from app.core.permissions import ANALYTICS_READ
from app.core.tenant import RequestContext
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def overview(ctx: RequestContext = Depends(require_permission(ANALYTICS_READ))):
    return AnalyticsService(ctx).overview()


@router.get("/sales")
def sales(period: Literal["daily", "monthly"] = "daily", span: int = Query(30, ge=1, le=366),
          ctx: RequestContext = Depends(require_permission(ANALYTICS_READ))):
    """`daily` returns `span` days, `monthly` returns `span` months (max 36)."""
    return AnalyticsService(ctx).sales(period, min(span, 36) if period == "monthly" else span)


@router.get("/products")
def products(ctx: RequestContext = Depends(require_permission(ANALYTICS_READ))):
    return AnalyticsService(ctx).products()
