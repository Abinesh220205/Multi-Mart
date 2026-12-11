"""Request-scoped middleware: request id + security headers, tenant hint extraction, rate limiting."""
from __future__ import annotations

import uuid

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings
from app.core.kv import kv

RESERVED_SUBDOMAINS = {"www", "app", "api", "admin"}
AUTH_LIMITED = ("login", "register", "forgot-password", "reset-password", "refresh")


def client_ip(request: Request) -> str:
    if settings.TRUST_PROXY_HEADERS:
        real = request.headers.get("x-real-ip")
        if real:
            return real.strip()
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def tenant_hint(request: Request) -> tuple[str, str] | None:
    """Where the *public* tenant comes from: header (SPA /store/<slug>), subdomain, or custom domain.

    This is only a hint for storefront traffic; authenticated dashboard traffic derives the tenant from the
    user's membership and the hint (if any) must agree with it.
    """
    slug = request.headers.get("x-tenant-slug")
    if slug:
        return "slug", slug.strip().lower()
    host = (request.headers.get("host") or "").split(":")[0].lower()
    if not host or host in settings.platform_hosts:
        return None
    suffix = f".{settings.BASE_DOMAIN}"
    if host.endswith(suffix):
        sub = host[: -len(suffix)]
        if sub and "." not in sub and sub not in RESERVED_SUBDOMAINS:
            return "slug", sub
        return None
    return "domain", host


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex[:16]
        request.state.tenant_hint = tenant_hint(request)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if settings.is_production:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not settings.RATE_LIMIT_ENABLED or request.method == "OPTIONS":
            return await call_next(request)
        path = request.url.path
        ip = client_ip(request)
        if request.method == "POST" and path.startswith(f"{settings.API_V1_PREFIX}/auth/") and path.rsplit("/", 1)[-1] in AUTH_LIMITED:
            bucket, limit = f"rl:auth:{ip}", settings.AUTH_RATE_LIMIT_PER_MINUTE
        else:
            bucket, limit = f"rl:api:{ip}", settings.RATE_LIMIT_PER_MINUTE
        count = await run_in_threadpool(kv.incr, bucket, 60)
        if count > limit:
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "rate_limited", "message": "Too many requests, please slow down", "details": None}},
                headers={"Retry-After": "60"},
            )
        return await call_next(request)
