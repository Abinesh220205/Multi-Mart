"""Password hashing, JWT handling, opaque tokens and secret encryption."""
from __future__ import annotations

import base64
import hashlib
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.errors import BadRequest, Unauthorized

ALGORITHM = "HS256"


# ---------------------------------------------------------------- passwords
def _prehash(password: str) -> bytes:
    # bcrypt only reads 72 bytes; pre-hashing avoids silent truncation of long passwords.
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), password_hash.encode("utf-8"))
    except ValueError:
        return False


def validate_password_strength(password: str) -> None:
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise BadRequest(
            "Password must be at least 8 characters and contain letters and digits", code="weak_password"
        )


# ---------------------------------------------------------------- JWT
def create_access_token(
    user_id: uuid.UUID, account_type: str, tenant_id: uuid.UUID | None = None
) -> tuple[str, str, int]:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jti = uuid.uuid4().hex
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "typ": account_type,
        "type": "access",
        "jti": jti,
        "iss": settings.JWT_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    if tenant_id:
        payload["tid"] = str(tenant_id)
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)
    return token, jti, int((expires - now).total_seconds())


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
            issuer=settings.JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "jti"]},
        )
    except jwt.ExpiredSignatureError:
        raise Unauthorized("Token expired", code="token_expired")
    except jwt.PyJWTError:
        raise Unauthorized("Invalid token", code="invalid_token")
    if payload.get("type") != "access":
        raise Unauthorized("Invalid token type", code="invalid_token")
    return payload


# ---------------------------------------------------------------- opaque tokens (refresh / email / reset)
def generate_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- secret encryption (tenant gateway keys)
def encrypt_secret(value: str) -> str:
    return Fernet(settings.fernet_key).encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    try:
        return Fernet(settings.fernet_key).decrypt(value.encode()).decode()
    except InvalidToken as exc:  # key rotated or data corrupted
        raise BadRequest("Stored secret cannot be decrypted; please re-enter it", code="secret_invalid") from exc


def slugify(value: str, max_len: int = 60) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:max_len].strip("-") or "item"
