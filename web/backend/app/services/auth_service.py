"""Registration, login, refresh-token rotation, logout, email verification and password reset."""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select, update

from app.core.config import settings
from app.core.database import as_aware, utcnow
from app.core.errors import BadRequest, Conflict, Forbidden, Unauthorized
from app.core.kv import kv
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
)
from app.core.tenant import RequestContext, bind_tenant, unscoped
from app.models.customer import Customer
from app.models.tenant import Tenant, TenantMember
from app.models.user import EmailToken, RefreshToken, User
from app.schemas.auth import (
    LoginRequest,
    MeResponse,
    RegisterRequest,
    TenantBrief,
    TokenResponse,
    UserOut,
)
from app.services.base import BaseService
from app.services.email_service import send_password_reset_email, send_verification_email

# Dummy hash so login timing does not reveal whether an email exists.
_DUMMY_HASH = hash_password("dummy-password-1")


class AuthService(BaseService):
    def __init__(self, ctx: RequestContext, tenant: Tenant | None = None):
        super().__init__(ctx)
        self.tenant = tenant  # resolved from host/header; required for customer flows

    # ------------------------------------------------------------ registration
    def register(self, data: RegisterRequest) -> User:
        validate_password_strength(data.password)
        with unscoped(self.db):
            existing = self.db.scalars(select(User).where(User.email == data.email)).first()
        if existing:
            raise Conflict("An account with this email already exists. Please log in.", code="email_taken")

        if data.account_type == "customer":
            if self.tenant is None:
                raise BadRequest("Customer registration requires a store", code="tenant_required")
            self._require_storefront_open(self.tenant)
        user = User(
            email=data.email,
            password_hash=hash_password(data.password),
            full_name=data.full_name,
            phone=data.phone,
            account_type="customer" if data.account_type == "customer" else "tenant_user",
            email_verified=False,
        )
        self.db.add(user)
        self.db.flush()
        if user.account_type == "customer":
            bind_tenant(self.db, self.tenant.id)  # type: ignore[union-attr]
            self._ensure_customer(user, self.tenant)  # type: ignore[arg-type]
        raw = self._issue_email_token(user, "verify_email", timedelta(hours=settings.EMAIL_TOKEN_EXPIRE_HOURS))
        self.audit("auth.register", "user", user.id, {"account_type": user.account_type},
                   tenant_id=self.tenant.id if self.tenant and user.account_type == "customer" else None)
        self.db.commit()
        send_verification_email(user.email, raw)
        return user

    # ------------------------------------------------------------ login
    def login(self, data: LoginRequest, user_agent: str | None = None) -> TokenResponse:
        with unscoped(self.db):
            user = self.db.scalars(select(User).where(User.email == data.email, User.deleted_at.is_(None))).first()
        ok = verify_password(data.password, user.password_hash if user else _DUMMY_HASH)
        if not user or not ok:
            self.audit("auth.login_failed", "user", None, {"email": data.email})
            self.db.commit()
            raise Unauthorized("Invalid email or password", code="invalid_credentials")
        if not user.is_active:
            raise Forbidden("This account has been suspended", code="account_suspended")

        tenant: Tenant | None = None
        role = "none"
        permissions: list[str] = []
        if user.account_type == "customer":
            if self.tenant is None:
                raise BadRequest("Please log in from a store page", code="tenant_required")
            self._require_storefront_open(self.tenant)
            tenant = self.tenant
            bind_tenant(self.db, tenant.id)
            customer = self._ensure_customer(user, tenant)
            if customer.status != "active":
                raise Forbidden("Your account has been blocked by this store", code="account_blocked")
            role = "customer"
        elif user.account_type == "tenant_user":
            with unscoped(self.db):
                member = self.db.scalars(
                    select(TenantMember)
                    .where(TenantMember.user_id == user.id, TenantMember.is_active.is_(True))
                    .order_by(TenantMember.created_at)
                ).unique().first()
                tenant = self.db.get(Tenant, member.tenant_id) if member else None
            if member and tenant:
                if tenant.status == "suspended" or tenant.deleted_at is not None:
                    raise Forbidden("This store has been suspended", code="tenant_suspended")
                role = member.role.name
                permissions = sorted(p.code for p in member.role.permissions)
        else:
            role = "super_admin"

        user.last_login_at = utcnow()
        self.audit("auth.login", "user", user.id, tenant_id=tenant.id if tenant else None)
        tokens = self._issue_tokens(user, tenant if user.account_type == "customer" else None, user_agent=user_agent)
        self.db.commit()
        return TokenResponse(
            **tokens,
            user=UserOut.model_validate(user),
            role=role,
            permissions=permissions,
            tenant=TenantBrief.model_validate(tenant) if tenant else None,
        )

    # ------------------------------------------------------------ refresh rotation
    def refresh(self, raw_token: str, user_agent: str | None = None) -> TokenResponse:
        token_hash = hash_token(raw_token)
        with unscoped(self.db):
            record = self.db.scalars(select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()).first()
            if record is None:
                raise Unauthorized("Invalid refresh token", code="invalid_refresh_token")
            if record.revoked_at is not None:
                # A rotated (already used) token is being replayed => the family may be stolen: revoke it all.
                self._revoke_family(record.family_id)
                self.db.commit()
                raise Unauthorized("Refresh token reuse detected; please log in again", code="refresh_reuse_detected")
            if as_aware(record.expires_at) < utcnow():
                raise Unauthorized("Refresh token expired", code="refresh_expired")
            user = self.db.get(User, record.user_id)
            if not user or not user.is_active or user.deleted_at is not None:
                raise Forbidden("This account has been suspended", code="account_suspended")

            tenant = None
            if record.tenant_id:
                tenant = self.db.get(Tenant, record.tenant_id)
                if tenant is None or tenant.status != "active":
                    raise Forbidden("This store is not available", code="tenant_unavailable")
            elif user.account_type == "tenant_user":
                member = self.db.scalars(
                    select(TenantMember).where(TenantMember.user_id == user.id, TenantMember.is_active.is_(True))
                ).unique().first()
                tenant = self.db.get(Tenant, member.tenant_id) if member else None
                if tenant and tenant.status == "suspended":
                    raise Forbidden("This store has been suspended", code="tenant_suspended")

            new_raw, new_record = self._create_refresh(user, record.tenant_id, record.family_id, user_agent)
            record.revoked_at = utcnow()
            record.replaced_by_id = new_record.id
            access, _, expires_in = create_access_token(user.id, user.account_type, record.tenant_id)
            role, permissions = self._role_for(user, tenant)
            self.db.commit()
            return TokenResponse(
                access_token=access,
                refresh_token=new_raw,
                expires_in=expires_in,
                user=UserOut.model_validate(user),
                role=role,
                permissions=permissions,
                tenant=TenantBrief.model_validate(tenant) if tenant else None,
            )

    def logout(self, refresh_token: str | None, access_jti: str | None, access_ttl: int | None) -> None:
        with unscoped(self.db):
            if refresh_token:
                record = self.db.scalars(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token))).first()
                if record and (self.ctx.user is None or record.user_id == self.ctx.user.id):
                    self._revoke_family(record.family_id)
            self.db.commit()
        if access_jti:
            kv.set(f"deny:{access_jti}", access_ttl or settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)

    # ------------------------------------------------------------ email verification / password reset
    def verify_email(self, raw: str) -> None:
        token = self._consume_email_token(raw, "verify_email")
        with unscoped(self.db):
            user = self.db.get(User, token.user_id)
            if user:
                user.email_verified = True
        self.db.commit()

    def resend_verification(self, user: User) -> None:
        if user.email_verified:
            return
        raw = self._issue_email_token(user, "verify_email", timedelta(hours=settings.EMAIL_TOKEN_EXPIRE_HOURS))
        self.db.commit()
        send_verification_email(user.email, raw)

    def forgot_password(self, email: str) -> None:
        """Always succeeds silently so the endpoint cannot be used to enumerate accounts."""
        with unscoped(self.db):
            user = self.db.scalars(select(User).where(User.email == email.lower(), User.deleted_at.is_(None))).first()
        if user and user.is_active:
            raw = self._issue_email_token(user, "reset_password", timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES))
            self.audit("auth.password_reset_requested", "user", user.id)
            self.db.commit()
            send_password_reset_email(user.email, raw)

    def reset_password(self, raw: str, new_password: str) -> None:
        validate_password_strength(new_password)
        token = self._consume_email_token(raw, "reset_password")
        with unscoped(self.db):
            user = self.db.get(User, token.user_id)
            if not user:
                raise BadRequest("Invalid or expired token", code="invalid_token")
            user.password_hash = hash_password(new_password)
            self._revoke_all(user.id)
            self.audit("auth.password_reset", "user", user.id)
        self.db.commit()

    def change_password(self, user: User, current: str, new: str) -> None:
        if not verify_password(current, user.password_hash):
            raise BadRequest("Current password is incorrect", code="wrong_password")
        validate_password_strength(new)
        with unscoped(self.db):
            user.password_hash = hash_password(new)
            self._revoke_all(user.id)
            self.audit("auth.password_changed", "user", user.id)
        self.db.commit()

    # ------------------------------------------------------------ helpers
    def me(self) -> MeResponse:
        assert self.ctx.user is not None
        return MeResponse(
            user=UserOut.model_validate(self.ctx.user),
            role=self.ctx.role or "none",
            permissions=sorted(self.ctx.permissions),
            tenant=TenantBrief.model_validate(self.ctx.tenant) if self.ctx.tenant else None,
        )

    def _role_for(self, user: User, tenant: Tenant | None) -> tuple[str, list[str]]:
        if user.account_type == "super_admin":
            return "super_admin", []
        if user.account_type == "customer":
            return "customer", []
        if tenant is None:
            return "none", []
        member = self.db.scalars(
            select(TenantMember).where(TenantMember.user_id == user.id, TenantMember.tenant_id == tenant.id)
        ).unique().first()
        if not member:
            return "none", []
        return member.role.name, sorted({p.code for p in member.role.permissions} | set(member.extra_permissions or []))

    def _require_storefront_open(self, tenant: Tenant) -> None:
        if tenant.status == "suspended":
            raise Forbidden("This store has been suspended", code="tenant_suspended")
        if tenant.status != "active":
            raise Forbidden("This store is not open yet", code="tenant_pending")

    def _ensure_customer(self, user: User, tenant: Tenant) -> Customer:
        customer = self.db.scalars(select(Customer).where(Customer.tenant_id == tenant.id, Customer.user_id == user.id)).first()
        if customer is None:
            customer = Customer(
                tenant_id=tenant.id, user_id=user.id, email=user.email, full_name=user.full_name, phone=user.phone
            )
            self.db.add(customer)
            self.db.flush()
        return customer

    def _create_refresh(self, user: User, tenant_id: uuid.UUID | None, family_id: uuid.UUID, user_agent: str | None):
        raw = generate_opaque_token()
        record = RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            family_id=family_id,
            tenant_id=tenant_id,
            expires_at=utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            user_agent=(user_agent or "")[:255] or None,
            ip=self.ctx.ip,
        )
        self.db.add(record)
        self.db.flush()
        return raw, record

    def _issue_tokens(self, user: User, tenant: Tenant | None, user_agent: str | None = None) -> dict:
        tenant_id = tenant.id if tenant else None
        access, _, expires_in = create_access_token(user.id, user.account_type, tenant_id)
        raw, _ = self._create_refresh(user, tenant_id, uuid.uuid4(), user_agent)
        return {"access_token": access, "refresh_token": raw, "expires_in": expires_in}

    def _revoke_family(self, family_id: uuid.UUID) -> None:
        self.db.execute(
            update(RefreshToken).where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow())
        )

    def _revoke_all(self, user_id: uuid.UUID) -> None:
        self.db.execute(
            update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=utcnow())
        )

    def _issue_email_token(self, user: User, purpose: str, ttl: timedelta) -> str:
        raw = generate_opaque_token()
        self.db.add(EmailToken(user_id=user.id, token_hash=hash_token(raw), purpose=purpose, expires_at=utcnow() + ttl))
        return raw

    def _consume_email_token(self, raw: str, purpose: str) -> EmailToken:
        with unscoped(self.db):
            token = self.db.scalars(
                select(EmailToken).where(EmailToken.token_hash == hash_token(raw), EmailToken.purpose == purpose).with_for_update()
            ).first()
            if token is None or token.used_at is not None or as_aware(token.expires_at) < utcnow():
                raise BadRequest("Invalid or expired token", code="invalid_token")
            token.used_at = utcnow()
        return token
