"""Store creation/profile, payment settings, employees and audit trail."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select

from app.core.config import settings
from app.core.database import utcnow
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import GRANTABLE_PERMISSIONS
from app.core.security import encrypt_secret, hash_password, validate_password_strength
from app.core.tenant import unscoped
from app.models.audit import AuditLog
from app.models.tenant import Role, Tenant, TenantMember
from app.models.user import User
from app.schemas.common import PageParams
from app.schemas.tenant import (
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
    PaymentSettingsIn,
    PaymentSettingsOut,
    TenantCreate,
    TenantUpdate,
)
from app.services.base import BaseService
from app.services.subscription_service import SubscriptionService, start_trial


class TenantService(BaseService):
    # ------------------------------------------------------------ create store
    def create_store(self, data: TenantCreate) -> Tenant:
        user = self.ctx.user
        assert user is not None
        if user.account_type != "tenant_user":
            raise Forbidden("Only business owner accounts can create a store", code="not_owner_account")
        with unscoped(self.db):
            has_store = self.db.scalar(select(func.count()).select_from(TenantMember).where(TenantMember.user_id == user.id))
            slug_taken = self.db.scalar(select(func.count()).select_from(Tenant).where(Tenant.slug == data.slug))
        if has_store:
            raise Conflict("You already own a store", code="store_exists")
        if slug_taken:
            raise Conflict("This store URL is already taken", code="slug_taken")

        auto = settings.AUTO_APPROVE_TENANTS
        tenant = Tenant(
            name=data.name.strip(),
            slug=data.slug,
            email=data.email or user.email,
            phone=data.phone,
            description=data.description,
            currency=data.currency,
            status="active" if auto else "pending",
            approved_at=utcnow() if auto else None,
            storefront={"theme_color": "#4f46e5", "hero_title": f"Welcome to {data.name.strip()}", "hero_subtitle": "Discover our latest products"},
            payment_settings={"razorpay_enabled": True, "cod_enabled": True},
        )
        with unscoped(self.db):
            self.db.add(tenant)
            self.db.flush()
            owner_role = self.db.scalars(select(Role).where(Role.name == "owner")).first()
            if owner_role is None:
                raise BadRequest("Platform roles are not initialised", code="roles_missing")
            member = TenantMember(tenant_id=tenant.id, user_id=user.id, role_id=owner_role.id, extra_permissions=[])
            self.db.add(member)
            start_trial(self.db, tenant)
            self.audit("tenant.created", "tenant", tenant.id, {"slug": tenant.slug}, tenant_id=tenant.id)
        self.db.commit()
        return tenant

    # ------------------------------------------------------------ profile
    def update_profile(self, data: TenantUpdate) -> Tenant:
        tenant = self.ctx.tenant
        assert tenant is not None
        payload = data.model_dump(exclude_unset=True)
        clear_threshold = payload.pop("clear_free_shipping_threshold", False)
        storefront = payload.pop("storefront", None)
        for key, value in payload.items():
            if key == "currency" and value:
                value = value.upper()
            setattr(tenant, key, value)
        if clear_threshold:
            tenant.free_shipping_threshold = None
        if storefront is not None:
            allowed = {"theme_color", "hero_title", "hero_subtitle", "hero_image", "banner_url", "layout", "announcement", "footer_text", "social_links"}
            tenant.storefront = {**(tenant.storefront or {}), **{k: v for k, v in storefront.items() if k in allowed}}
        self.audit("tenant.updated", "tenant", tenant.id, {k: v for k, v in data.model_dump(exclude_unset=True).items()})
        self.db.commit()
        return tenant

    # ------------------------------------------------------------ payment settings
    def payment_settings_out(self) -> PaymentSettingsOut:
        from app.services.payment_gateway import gateway_mode

        tenant = self.ctx.tenant
        assert tenant is not None
        ps = tenant.payment_settings or {}
        return PaymentSettingsOut(
            razorpay_enabled=bool(ps.get("razorpay_enabled", True)),
            cod_enabled=bool(ps.get("cod_enabled", True)),
            razorpay_key_id=ps.get("razorpay_key_id"),
            has_key_secret=bool(ps.get("razorpay_key_secret_enc")),
            has_webhook_secret=bool(ps.get("razorpay_webhook_secret_enc")),
            gateway_mode=gateway_mode(tenant),
            webhook_url_path=f"{settings.API_V1_PREFIX}/payments/webhook/{tenant.slug}",
        )

    def update_payment_settings(self, data: PaymentSettingsIn) -> PaymentSettingsOut:
        tenant = self.ctx.tenant
        assert tenant is not None
        ps = dict(tenant.payment_settings or {})
        if data.razorpay_enabled is not None:
            ps["razorpay_enabled"] = data.razorpay_enabled
        if data.cod_enabled is not None:
            ps["cod_enabled"] = data.cod_enabled
        if data.razorpay_key_id is not None:
            ps["razorpay_key_id"] = data.razorpay_key_id.strip() or None
        if data.razorpay_key_secret:
            ps["razorpay_key_secret_enc"] = encrypt_secret(data.razorpay_key_secret.strip())
        if data.razorpay_webhook_secret:
            ps["razorpay_webhook_secret_enc"] = encrypt_secret(data.razorpay_webhook_secret.strip())
        if not ps.get("razorpay_enabled", True) and not ps.get("cod_enabled", True):
            raise BadRequest("At least one payment method must stay enabled", code="no_payment_method")
        tenant.payment_settings = ps  # reassign so the JSON change is detected
        self.audit("tenant.payment_settings_updated", "tenant", tenant.id, {"keys": [k for k in ps if not k.endswith("_enc")]})
        self.db.commit()
        return self.payment_settings_out()

    # ------------------------------------------------------------ employees
    def _employee_out(self, m: TenantMember) -> EmployeeOut:
        extra = list(m.extra_permissions or [])
        return EmployeeOut(
            id=m.id,
            user_id=m.user_id,
            email=m.user.email,
            full_name=m.user.full_name,
            role=m.role.name,
            job_title=m.job_title,
            extra_permissions=extra,
            permissions=sorted({p.code for p in m.role.permissions} | set(extra)),
            is_active=m.is_active,
            created_at=m.created_at,
        )

    def list_employees(self) -> list[EmployeeOut]:
        stmt = select(TenantMember).where(TenantMember.tenant_id == self.tenant_id).order_by(TenantMember.created_at)
        return [self._employee_out(m) for m in self.db.scalars(stmt).unique().all()]

    def _validate_extra(self, perms: list[str]) -> list[str]:
        invalid = set(perms) - GRANTABLE_PERMISSIONS
        if invalid:
            raise BadRequest(f"Invalid permissions: {', '.join(sorted(invalid))}", code="invalid_permissions")
        return sorted(set(perms))

    def create_employee(self, data: EmployeeCreate) -> EmployeeOut:
        SubscriptionService(self.ctx).enforce("staff")
        validate_password_strength(data.password)
        extra = self._validate_extra(data.extra_permissions)
        with unscoped(self.db):
            if self.db.scalars(select(User).where(User.email == data.email.lower())).first():
                raise Conflict("A user with this email already exists", code="email_taken")
            role = self.db.scalars(select(Role).where(Role.name == "staff")).first()
            user = User(
                email=data.email.lower(), password_hash=hash_password(data.password), full_name=data.full_name.strip(),
                account_type="tenant_user", email_verified=True,
            )
            self.db.add(user)
            self.db.flush()
        member = TenantMember(
            tenant_id=self.tenant_id, user_id=user.id, role_id=role.id, extra_permissions=extra, job_title=data.job_title
        )
        self.db.add(member)
        self.audit("employee.created", "tenant_member", member.id, {"email": user.email, "extra_permissions": extra})
        self.db.commit()
        self.db.refresh(member)
        return self._employee_out(member)

    def _get_member(self, member_id: uuid.UUID) -> TenantMember:
        member = self.db.scalars(
            select(TenantMember).where(TenantMember.tenant_id == self.tenant_id, TenantMember.id == member_id)
        ).unique().first()
        if member is None:
            raise NotFound("Employee not found", code="employee_not_found")
        return member

    def update_employee(self, member_id: uuid.UUID, data: EmployeeUpdate) -> EmployeeOut:
        member = self._get_member(member_id)
        if member.role.name == "owner":
            raise Forbidden("The store owner cannot be modified", code="owner_protected")
        if data.job_title is not None:
            member.job_title = data.job_title
        if data.extra_permissions is not None:
            member.extra_permissions = self._validate_extra(data.extra_permissions)
        if data.is_active is not None:
            member.is_active = data.is_active
        self.audit("employee.updated", "tenant_member", member.id, data.model_dump(exclude_unset=True))
        self.db.commit()
        return self._employee_out(member)

    def remove_employee(self, member_id: uuid.UUID) -> None:
        member = self._get_member(member_id)
        if member.role.name == "owner":
            raise Forbidden("The store owner cannot be removed", code="owner_protected")
        member.is_active = False
        self.audit("employee.deactivated", "tenant_member", member.id)
        self.db.commit()

    # ------------------------------------------------------------ audit log
    def audit_logs(self, params: PageParams, action: str | None) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog).where(AuditLog.tenant_id == self.tenant_id)
        if action:
            stmt = stmt.where(AuditLog.action.like(f"{action}%"))
        stmt = stmt.order_by(AuditLog.created_at.desc(), AuditLog.id)
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.scalars(stmt.limit(params.page_size).offset(params.offset)).all()
        return list(rows), int(total)

