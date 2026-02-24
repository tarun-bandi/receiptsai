from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class ProviderType(str, Enum):
    SQUARE = "square"
    STRIPE = "stripe"
    CLOVER = "clover"


@dataclass
class NormalizedLineItem:
    name: str
    quantity: int
    unit_price_cents: int
    total_cents: int


@dataclass
class NormalizedPayment:
    provider_payment_id: str
    provider_merchant_id: str
    amount_cents: int
    tax_cents: int
    tip_cents: int
    card_brand: str | None
    card_last_four: str | None
    transaction_at: datetime
    line_items: list[NormalizedLineItem] = field(default_factory=list)


@dataclass
class OAuthResult:
    provider_merchant_id: str
    access_token: str
    refresh_token: str | None
    expires_at: datetime | None
    business_name: str | None


@dataclass
class LocationInfo:
    provider_location_id: str
    name: str
    address: str | None


@dataclass
class DeviceInfo:
    provider_device_id: str
    provider_location_id: str | None
    name: str | None


class POSProvider(ABC):
    provider_type: ProviderType

    @abstractmethod
    def get_authorize_url(self, state: str) -> str:
        ...

    @abstractmethod
    async def exchange_code(self, code: str) -> OAuthResult:
        ...

    @abstractmethod
    async def refresh_access_token(self, refresh_token: str) -> OAuthResult:
        ...

    @abstractmethod
    async def verify_webhook(self, body: bytes, headers: dict, request_url: str) -> bool:
        ...

    @abstractmethod
    async def parse_webhook(self, body: bytes) -> NormalizedPayment | None:
        ...

    @abstractmethod
    async def fetch_full_payment(self, access_token: str, payment_id: str) -> NormalizedPayment:
        ...

    @abstractmethod
    async def list_locations(self, access_token: str) -> list[LocationInfo]:
        ...

    @abstractmethod
    async def list_devices(self, access_token: str) -> list[DeviceInfo]:
        ...

    async def display_receipt_qr(
        self,
        access_token: str,
        device_id: str,
        receipt_token: str,
        merchant_name: str,
    ) -> None:
        pass  # No-op default -- not all providers support terminal QR

    @property
    def supports_terminal_qr(self) -> bool:
        return False
