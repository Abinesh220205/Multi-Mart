import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import get_optional_ctx, require_permission
from app.core.permissions import CATEGORIES_MANAGE, PRODUCTS_READ
from app.core.tenant import RequestContext
from app.schemas.catalog import CategoryCreate, CategoryOut, CategoryUpdate
from app.schemas.common import Message
from app.services.catalog_service import CategoryService

router = APIRouter(prefix="/categories", tags=["Categories"])


def _out(c) -> CategoryOut:
    return CategoryOut.model_validate(c)


@router.get("", response_model=list[CategoryOut])
def list_categories(ctx: RequestContext = Depends(get_optional_ctx)):
    public = not (ctx.is_staff_side and ctx.has(PRODUCTS_READ))
    return CategoryService(ctx).list(public)


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryCreate, ctx: RequestContext = Depends(require_permission(CATEGORIES_MANAGE))):
    return _out(CategoryService(ctx).create(data))


@router.patch("/{category_id}", response_model=CategoryOut)
def update_category(category_id: uuid.UUID, data: CategoryUpdate, ctx: RequestContext = Depends(require_permission(CATEGORIES_MANAGE))):
    return _out(CategoryService(ctx).update(category_id, data))


@router.delete("/{category_id}", response_model=Message)
def delete_category(category_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(CATEGORIES_MANAGE))):
    CategoryService(ctx).delete(category_id)
    return Message(message="Category deleted")
