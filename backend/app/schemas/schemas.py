from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# -- Auth schemas -------------------------------------------------------------


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    display_name: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AppleSignInRequest(BaseModel):
    identity_token: str
    display_name: str | None = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str | None = None
    display_name: str | None = None
    created_at: datetime


# -- Receipt schemas ----------------------------------------------------------


class ReceiptLineItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    quantity: int
    unit_price_cents: int
    total_cents: int


class ReceiptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    token: str
    merchant_name: str
    provider: str = "square"
    amount_cents: int
    tax_cents: int
    tip_cents: int
    card_brand: str | None = None
    card_last_four: str | None = None
    transaction_at: datetime
    claimed_at: datetime | None = None
    pdf_s3_key: str | None = None
    line_items: list[ReceiptLineItemResponse] = []


class ReceiptListResponse(BaseModel):
    receipts: list[ReceiptResponse]
    total: int
    page: int
    per_page: int


# -- Merchant schemas ---------------------------------------------------------


class MerchantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_name: str
    provider: str = "square"
    provider_merchant_id: str
