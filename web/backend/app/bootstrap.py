"""Idempotent platform initialisation: permissions, system roles, default plans, optional super admin."""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import PERMISSION_DESCRIPTIONS, SYSTEM_ROLES
from app.core.security import hash_password
from app.core.tenant import unscoped
from app.models.tenant import Permission, Role
from app.models.user import User
from app.services.subscription_service import ensure_default_plans

logger = logging.getLogger(__name__)


def init_platform(db: Session) -> None:
    with unscoped(db):
        existing = {p.code: p for p in db.scalars(select(Permission)).all()}
        for code, desc in PERMISSION_DESCRIPTIONS.items():
            if code not in existing:
                perm = Permission(code=code, description=desc)
                db.add(perm)
                existing[code] = perm
        db.flush()
        for name, (desc, codes) in SYSTEM_ROLES.items():
            role = db.scalars(select(Role).where(Role.name == name)).first()
            if role is None:
                role = Role(name=name, description=desc)
                db.add(role)
            role.permissions = [existing[c] for c in codes]
        db.commit()
    ensure_default_plans(db)
    if settings.SUPERADMIN_EMAIL and settings.SUPERADMIN_PASSWORD:
        with unscoped(db):
            email = settings.SUPERADMIN_EMAIL.lower()
            if not db.scalars(select(User).where(User.email == email)).first():
                db.add(User(email=email, password_hash=hash_password(settings.SUPERADMIN_PASSWORD), full_name="Platform Admin",
                            account_type="super_admin", email_verified=True))
                db.commit()
                logger.info("Created bootstrap super admin %s", email)
