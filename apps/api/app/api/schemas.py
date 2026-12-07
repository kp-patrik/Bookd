from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class OTPRequest(BaseModel):
    phone: str = Field(min_length=7, max_length=32)


class OTPVerifyRequest(OTPRequest):
    code: str = Field(pattern=r'^\d{6}$')


class RefreshRequest(BaseModel):
    refresh_token: str
    device_id: UUID | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = 'bearer'


class Page(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class BookingCreate(BaseModel):
    business_id: UUID
    location_id: UUID
    service_id: UUID
    staff_id: UUID | None = None
    starts_at: datetime
    party_size: int = Field(default=1, ge=1, le=1)
    idempotency_key: str = Field(min_length=8, max_length=128)
    hold: bool = True


class BookingAction(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
    idempotency_key: str = Field(min_length=8, max_length=128)


class AvailabilityQuery(BaseModel):
    service_id: UUID
    date_from: date
    date_to: date
    staff_id: UUID | None = None
    location_id: UUID | None = None

    @model_validator(mode='after')
    def validate_range(self) -> 'AvailabilityQuery':
        if self.date_to < self.date_from:
            raise ValueError('date_to must be on or after date_from')
        return self


class BusinessOut(APIModel):
    id: UUID
    name: str
    slug: str
    description: str | None
    currency: str


class BookingOut(APIModel):
    id: UUID
    business_id: UUID
    location_id: UUID
    status: str
    starts_at: datetime
    ends_at: datetime
    hold_expires_at: datetime | None
    party_size: int


class ServiceOut(APIModel):
    id: UUID
    name: str
    duration_minutes: int
    price: Decimal
