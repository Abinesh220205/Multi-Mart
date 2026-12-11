import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import get_optional_ctx, require_customer, require_permission
from app.core.permissions import REVIEWS_MODERATE
from app.core.tenant import RequestContext
from app.schemas.commerce import ReviewCreate, ReviewOut
from app.schemas.common import Page, PageParams, make_page, page_params
from app.services.customer_service import ReviewService

router = APIRouter(tags=["Reviews"])


@router.get("/products/{product_id}/reviews", response_model=Page[ReviewOut])
def list_reviews(product_id: uuid.UUID, params: PageParams = Depends(page_params), ctx: RequestContext = Depends(get_optional_ctx)):
    items, total = ReviewService(ctx).list_for_product(product_id, params)
    return make_page(items, total, params)


@router.post("/products/{product_id}/reviews", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def create_review(product_id: uuid.UUID, data: ReviewCreate, ctx: RequestContext = Depends(require_customer)):
    """Only customers with a delivered order containing the product may review it (one review per product)."""
    return ReviewService(ctx).create(product_id, data)


@router.patch("/reviews/{review_id}/visibility", response_model=ReviewOut)
def moderate_review(review_id: uuid.UUID, visible: bool, ctx: RequestContext = Depends(require_permission(REVIEWS_MODERATE))):
    return ReviewService(ctx).set_visibility(review_id, visible)
