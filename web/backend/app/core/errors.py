"""Domain exceptions mapped to a consistent JSON error envelope: {"error": {"code", "message", "details"}}."""
from __future__ import annotations

from typing import Any


class AppError(Exception):
    status_code = 400
    code = "bad_request"
    default_message = "Bad request"

    def __init__(self, message: str | None = None, *, code: str | None = None, details: Any = None):
        self.message = message or self.default_message
        if code:
            self.code = code
        self.details = details
        super().__init__(self.message)


class BadRequest(AppError):
    status_code = 400


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "Authentication required"


class PaymentRequired(AppError):
    status_code = 402
    code = "plan_limit_exceeded"
    default_message = "Plan limit reached"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"
    default_message = "You do not have permission to perform this action"


class NotFound(AppError):
    status_code = 404
    code = "not_found"
    default_message = "Resource not found"


class Conflict(AppError):
    status_code = 409
    code = "conflict"
    default_message = "Conflict"


class Unprocessable(AppError):
    status_code = 422
    code = "unprocessable"
    default_message = "Unprocessable request"


class TooManyRequests(AppError):
    status_code = 429
    code = "rate_limited"
    default_message = "Too many requests"


class ServiceUnavailable(AppError):
    status_code = 503
    code = "service_unavailable"
    default_message = "Service unavailable"


class TenantContextError(RuntimeError):
    """Raised when tenant-scoped data would be written/read without a valid tenant context."""


class CrossTenantViolation(RuntimeError):
    """Raised when code attempts to write a record belonging to a different tenant."""
