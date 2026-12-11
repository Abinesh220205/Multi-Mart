from __future__ import annotations

import re
import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    # "customer" registers a shopper in the store identified by the request (X-Tenant-Slug / host);
    # "owner" registers a business owner who then creates a store via POST /tenants.
    account_type: Literal["customer", "owner"] = "customer"

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.lower()

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name is required")
        return v

    @field_validator("phone")
    @classmethod
    def phone_format(cls, v: str | None) -> str | None:
        if v and not re.fullmatch(r"[0-9+\-\s()]{7,20}", v):
            raise ValueError("Invalid phone number")
        return v


class LoginRequest(BaseModel):
    # Plain string on purpose: login only looks the address up, so reserved-looking domains
    # (e.g. the seeded *.test demo accounts) must not be rejected here. Registration stays strict.
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v:
            raise ValueError("Enter a valid email address")
        return v


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)


class UserOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    account_type: str
    is_active: bool
    email_verified: bool


class TenantBrief(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    logo_url: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
    role: str  # super_admin | owner | staff | customer | none
    permissions: list[str] = []
    tenant: TenantBrief | None = None


class MeResponse(BaseModel):
    user: UserOut
    role: str
    permissions: list[str]
    tenant: TenantBrief | None = None
