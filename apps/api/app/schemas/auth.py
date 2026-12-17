from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=10, max_length=1024)
    full_name: str = Field(..., min_length=1, max_length=200)
    company_name: str = Field(..., min_length=1, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=1024)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    timezone: str


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    plan: str
    beta_status: str = "approved"


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    is_default: bool
    timezone: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class RegisterResponse(TokenResponse):
    account: AccountResponse
    workspace: WorkspaceResponse


class AccountRef(BaseModel):
    id: uuid.UUID
    name: str
    role: str


class MeResponse(BaseModel):
    user: UserResponse
    account: AccountResponse
    workspace: WorkspaceResponse
    role: str
    permissions: list[str]
    email_verified: bool = False
    accounts: list[AccountRef] = []


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)
    password: str = Field(..., min_length=10, max_length=1024)


class TokenOnly(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)


class AcceptInviteRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=200)
    password: str = Field(..., min_length=10, max_length=1024)
    full_name: str | None = Field(default=None, max_length=200)


class InviteCreate(BaseModel):
    email: EmailStr
    role: str = Field(..., pattern="^(admin|member|viewer)$")


class InviteOut(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    expires_at: str
    invite_url: str | None = None
    email_sent: bool = False


class RoleChange(BaseModel):
    role: str = Field(..., pattern="^(admin|member|viewer)$")


class MemberOut(BaseModel):
    membership_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    status: str


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
