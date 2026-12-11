import uuid

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_permission
from app.core.permissions import INVENTORY_READ, INVENTORY_WRITE
from app.core.tenant import RequestContext
from app.schemas.catalog import InventoryAdjust, InventoryOut, StockMovementOut
from app.schemas.common import Page, PageParams, make_page, page_params
from app.services.inventory_service import InventoryService

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("", response_model=Page[InventoryOut])
def list_inventory(q: str | None = Query(None, max_length=100), low_stock: bool | None = None, params: PageParams = Depends(page_params),
                   ctx: RequestContext = Depends(require_permission(INVENTORY_READ))):
    items, total = InventoryService(ctx).list(q, low_stock, params)
    return make_page(items, total, params)


@router.get("/movements", response_model=Page[StockMovementOut])
def movements(product_id: uuid.UUID | None = None, params: PageParams = Depends(page_params),
              ctx: RequestContext = Depends(require_permission(INVENTORY_READ))):
    rows, total = InventoryService(ctx).movements(product_id, params)
    return make_page([StockMovementOut.model_validate(r) for r in rows], total, params)


@router.get("/{product_id}", response_model=list[InventoryOut])
def product_stock(product_id: uuid.UUID, ctx: RequestContext = Depends(require_permission(INVENTORY_READ))):
    return InventoryService(ctx).product_stock(product_id)


@router.patch("/{product_id}", response_model=list[InventoryOut])
def adjust_stock(product_id: uuid.UUID, data: InventoryAdjust, ctx: RequestContext = Depends(require_permission(INVENTORY_WRITE))):
    """Adjust by delta (`quantity_change`) or absolute value (`set_quantity`); every change is written to the ledger."""
    return InventoryService(ctx).adjust(product_id, data)
