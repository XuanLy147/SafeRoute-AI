from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.core.validation import Email
from app.models.entities import UserRole


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(..., min_length=6, max_length=128)


NewPassword = Annotated[str, Field(min_length=8, max_length=128, description="Mật khẩu mới, tối thiểu 8 ký tự")]


class RegisterRequest(BaseModel):
    full_name: str | None = Field(None, max_length=200)
    email: Email
    password: NewPassword
    role: UserRole | None = UserRole.USER


class TokenResponse(BaseModel):
    full_name: str | None = None
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    user_id: int
    email: str


class UserProfileResponse(BaseModel):
    full_name: str | None = None
    id: int
    email: str
    role: UserRole
    created_at: datetime


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., max_length=128)
    new_password: NewPassword


class ResetPasswordRequest(BaseModel):
    email: Email
    code: str = Field(..., min_length=10, max_length=20, description="Mã một lần do quản trị viên cấp")
    new_password: NewPassword


class DeleteAccountRequest(BaseModel):
    password: str = Field(..., max_length=128)


class AccountDeleted(BaseModel):
    deleted: bool = True
