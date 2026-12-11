from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import _lookup_tenant, access_token_info, get_ctx
from app.core.database import get_db
from app.core.tenant import RequestContext
from app.middleware.request import client_ip
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserOut,
    VerifyEmailRequest,
)
from app.schemas.common import Message
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def anon_service(request: Request, background: BackgroundTasks, db: Session = Depends(get_db)) -> AuthService:
    """Auth endpoints run before a user exists; the (optional) store comes from the host / X-Tenant-Slug hint."""
    hint = getattr(request.state, "tenant_hint", None)
    tenant = _lookup_tenant(db, hint) if hint else None
    ctx = RequestContext(db=db, ip=client_ip(request), request_id=getattr(request.state, "request_id", None), background=background)
    return AuthService(ctx, tenant)


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, service: AuthService = Depends(anon_service)):
    """Register a shopper (store taken from X-Tenant-Slug/host) or a business owner (account_type=owner)."""
    return service.register(data)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, request: Request, service: AuthService = Depends(anon_service)):
    return service.login(data, request.headers.get("user-agent"))


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, request: Request, service: AuthService = Depends(anon_service)):
    """Rotates the refresh token: the presented token is revoked and a new one issued; replays revoke the whole family."""
    return service.refresh(data.refresh_token, request.headers.get("user-agent"))


@router.post("/logout", response_model=Message)
def logout(data: LogoutRequest, claims: dict = Depends(access_token_info), service: AuthService = Depends(anon_service)):
    ttl = None
    if claims.get("exp"):
        from datetime import datetime, timezone

        ttl = max(1, int(claims["exp"] - datetime.now(timezone.utc).timestamp()))
    service.logout(data.refresh_token, claims.get("jti"), ttl)
    return Message(message="Logged out")


@router.post("/forgot-password", response_model=Message)
def forgot_password(data: ForgotPasswordRequest, service: AuthService = Depends(anon_service)):
    service.forgot_password(data.email)
    return Message(message="If an account exists for this email, a reset link has been sent")


@router.post("/reset-password", response_model=Message)
def reset_password(data: ResetPasswordRequest, service: AuthService = Depends(anon_service)):
    service.reset_password(data.token, data.new_password)
    return Message(message="Password updated. Please log in.")


@router.post("/verify-email", response_model=Message)
def verify_email(data: VerifyEmailRequest, service: AuthService = Depends(anon_service)):
    service.verify_email(data.token)
    return Message(message="Email verified")


@router.post("/resend-verification", response_model=Message)
def resend_verification(ctx: RequestContext = Depends(get_ctx)):
    AuthService(ctx).resend_verification(ctx.user)  # type: ignore[arg-type]
    return Message(message="Verification email sent")


@router.get("/me", response_model=MeResponse)
def me(ctx: RequestContext = Depends(get_ctx)):
    return AuthService(ctx).me()


@router.patch("/me", response_model=MeResponse)
def update_me(data: UpdateProfileRequest, ctx: RequestContext = Depends(get_ctx)):
    user = ctx.user
    assert user is not None
    values = data.model_dump(exclude_unset=True)
    for k, v in values.items():
        setattr(user, k, v)
        if ctx.customer is not None:
            setattr(ctx.customer, k, v)
    ctx.db.commit()
    return AuthService(ctx).me()


@router.post("/change-password", response_model=Message)
def change_password(data: ChangePasswordRequest, ctx: RequestContext = Depends(get_ctx)):
    AuthService(ctx).change_password(ctx.user, data.current_password, data.new_password)  # type: ignore[arg-type]
    return Message(message="Password changed. Please log in again.")
