import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from starlette.exceptions import HTTPException as StarletteHTTPException

import app.models  # noqa: F401  (register all models)
from app.api.v1 import api_router
from app.bootstrap import init_platform
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.errors import AppError, CrossTenantViolation, TenantContextError
from app.core.kv import kv
from app.core.tenant import unscoped
from app.middleware.request import RateLimitMiddleware, RequestContextMiddleware
from app.models.tenant import Tenant
from app.tasks.context import run_in_tenant
from app.tasks.notifications import expire_pending_orders

logger = logging.getLogger("app")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def _sweep_pending_orders() -> None:
    """Periodic job: expire unpaid online orders for every tenant, each inside its own tenant context."""
    if not kv.acquire_lock("job:expire-orders", 55):  # one worker at a time
        return
    db = SessionLocal()
    try:
        with unscoped(db):
            tenant_ids = list(db.scalars(select(Tenant.id).where(Tenant.deleted_at.is_(None))).all())
    finally:
        db.close()
    for tid in tenant_ids:
        run_in_tenant(tid, expire_pending_orders)


async def _job_loop() -> None:
    while True:
        await asyncio.sleep(60)
        try:
            await run_in_threadpool(_sweep_pending_orders)
        except Exception:  # noqa: BLE001
            logger.exception("Background sweep failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_for_runtime()
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        await run_in_threadpool(init_platform, db)
    finally:
        db.close()
    task = asyncio.create_task(_job_loop()) if settings.ENABLE_BACKGROUND_JOBS else None
    yield
    if task:
        task.cancel()


def create_app() -> FastAPI:
    docs = None if settings.is_production else "/docs"
    app = FastAPI(title=settings.PROJECT_NAME, version="1.0.0", lifespan=lifespan, docs_url=docs,
                  redoc_url=None, openapi_url=None if settings.is_production else "/openapi.json")

    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins_list, allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Tenant-Slug", "Idempotency-Key"], max_age=600,
    )

    def error(status: int, code: str, message: str, details=None, headers=None) -> JSONResponse:
        return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details}}, headers=headers)

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return error(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"][1:]) or str(e["loc"][0]), "message": e["msg"]} for e in exc.errors()]
        return error(422, "validation_error", "Invalid request data", details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        return error(exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(CrossTenantViolation)
    async def cross_tenant(_: Request, exc: CrossTenantViolation):
        logger.error("Cross-tenant write blocked: %s", exc)
        return error(403, "cross_tenant_violation", "Operation not permitted")

    @app.exception_handler(TenantContextError)
    async def tenant_ctx(_: Request, exc: TenantContextError):
        logger.error("Missing tenant context: %s", exc)
        return error(400, "tenant_required", "A store context is required")

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        logger.exception("Unhandled error", exc_info=exc)
        return error(500, "internal_error", "Something went wrong")

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    uploads = Path(settings.UPLOAD_DIR)
    uploads.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(uploads)), name="uploads")

    @app.get("/health", tags=["System"])
    def health():
        return {"status": "ok"}

    @app.get("/ready", tags=["System"])
    def ready():
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ready"}

    return app


app = create_app()
