"""Request/response shapes for accounts. Owner: Person 1."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.limits import Language, NewPassword, Password


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: NewPassword
    language: Language = "en"


class LoginIn(BaseModel):
    email: EmailStr
    password: Password


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=4096)


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: str
    language: str
    email_verified: bool


class UpdateMeIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    language: Language | None = None
    current_password: Password | None = None
    new_password: NewPassword | None = None


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=200, description="The token from the email link")


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=20, max_length=200, description="The token from the email link")
    new_password: NewPassword


class AccountMessageOut(BaseModel):
    detail: str


class DeleteAccountIn(BaseModel):
    """PRIV-002: the password confirms it really is the owner deleting the account."""

    password: Password
