"""Generic image upload for store branding (logo, banner) and category images."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app.api.deps import require_tenant_member
from app.core.config import settings
from app.core.errors import Forbidden
from app.core.permissions import CATEGORIES_MANAGE, PRODUCTS_WRITE, SETTINGS_MANAGE
from app.core.tenant import RequestContext
from app.utils.files import save_image

router = APIRouter(prefix="/uploads", tags=["Uploads"])


class UploadOut(BaseModel):
    url: str


@router.post("/image", response_model=UploadOut, status_code=201)
async def upload_image(file: UploadFile = File(...), ctx: RequestContext = Depends(require_tenant_member)):
    """Store an image in the caller's own store folder and return its URL.

    Allowed for anyone who can edit settings, categories or products. Size-limited and content-sniffed;
    the client filename and content type are never trusted. The file is kept at its original quality.
    """
    if not any(ctx.has(p) for p in (SETTINGS_MANAGE, CATEGORIES_MANAGE, PRODUCTS_WRITE)):
        raise Forbidden("You do not have permission to upload images", code="forbidden")
    content = await file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    assert ctx.tenant is not None
    url = await run_in_threadpool(save_image, ctx.tenant.id, content)
    return UploadOut(url=url)
