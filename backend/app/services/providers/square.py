from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from app.config import get_settings

from .base import (
    DeviceInfo,
    LocationInfo,
    NormalizedLineItem,
    NormalizedPayment,
    OAuthResult,
    POSProvider,
    ProviderType,
)

logger = logging.getLogger(__name__)

SCOPES = [
    "PAYMENTS_READ",
    "ORDERS_READ",
    "MERCHANT_PROFILE_READ",
    "DEVICE_CREDENTIAL_MANAGEMENT",
]


class SquareProvider(POSProvider):
    provider_type = ProviderType.SQUARE

    # ── OAuth ────────────────────────────────────────────────────────────────

    def get_authorize_url(self, state: str) -> str:
        settings = get_settings()
        params = {
            "client_id": settings.square_application_id,
            "scope": " ".join(SCOPES),
            "session": "false",
            "state": state,
        }
        return f"{settings.square_base_url}/oauth2/authorize?{urlencode(params)}"

    async def exchange_code(self, code: str) -> OAuthResult:
        settings = get_settings()
        async with httpx.AsyncClient(base_url=settings.square_base_url) as client:
            response = await client.post(
                "/oauth2/token",
                json={
                    "client_id": settings.square_application_id,
                    "client_secret": settings.square_application_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                },
            )
            response.raise_for_status()
            data = response.json()

        return OAuthResult(
            provider_merchant_id=data["merchant_id"],
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            expires_at=None,  # Square tokens don't have a fixed expiry in response
            business_name=None,  # Fetched later via locations
        )

    async def refresh_access_token(self, refresh_token: str) -> OAuthResult:
        settings = get_settings()
        async with httpx.AsyncClient(base_url=settings.square_base_url) as client:
            response = await client.post(
                "/oauth2/token",
                json={
                    "client_id": settings.square_application_id,
                    "client_secret": settings.square_application_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            response.raise_for_status()
            data = response.json()

        return OAuthResult(
            provider_merchant_id=data["merchant_id"],
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            expires_at=None,
            business_name=None,
        )

    # ── Webhooks ─────────────────────────────────────────────────────────────

    async def verify_webhook(self, body: bytes, headers: dict, request_url: str) -> bool:
        settings = get_settings()
        key = settings.square_webhook_signature_key
        if not key:
            logger.warning("Square webhook signature key not configured, skipping verification")
            return True

        signature = headers.get("x-square-hmacsha256-signature")
        if not signature:
            return False

        payload = request_url.encode("utf-8") + body
        expected = base64.b64encode(
            hmac.new(key.encode("utf-8"), payload, hashlib.sha256).digest()
        ).decode("utf-8")
        return hmac.compare_digest(expected, signature)

    async def parse_webhook(self, body: bytes) -> NormalizedPayment | None:
        data = json.loads(body)
        event_type = data.get("type", "")

        if event_type not in ("payment.updated", "payment.completed"):
            return None

        payment = data.get("data", {}).get("object", {}).get("payment", {})
        payment_id = payment.get("id")
        merchant_id = data.get("merchant_id")
        if not payment_id or not merchant_id:
            return None

        amount_cents = payment.get("amount_money", {}).get("amount", 0)
        tax_cents = payment.get("tax_money", {}).get("amount", 0)
        tip_cents = payment.get("tip_money", {}).get("amount", 0)

        card_details = payment.get("card_details", {}).get("card", {})
        card_brand = card_details.get("card_brand")
        card_last_four = card_details.get("last_4")

        created_at = payment.get("created_at")
        if created_at:
            transaction_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        else:
            transaction_at = datetime.now(timezone.utc)

        return NormalizedPayment(
            provider_payment_id=payment_id,
            provider_merchant_id=merchant_id,
            amount_cents=amount_cents,
            tax_cents=tax_cents,
            tip_cents=tip_cents,
            card_brand=card_brand,
            card_last_four=card_last_four,
            transaction_at=transaction_at,
        )

    # ── API calls ────────────────────────────────────────────────────────────

    async def fetch_full_payment(self, access_token: str, payment_id: str) -> NormalizedPayment:
        settings = get_settings()
        async with httpx.AsyncClient(
            base_url=settings.square_base_url,
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        ) as client:
            # Fetch payment
            resp = await client.get(f"/v2/payments/{payment_id}")
            resp.raise_for_status()
            payment = resp.json().get("payment", {})

            amount_cents = payment.get("amount_money", {}).get("amount", 0)
            tax_cents = payment.get("tax_money", {}).get("amount", 0)
            tip_cents = payment.get("tip_money", {}).get("amount", 0)

            card_details = payment.get("card_details", {}).get("card", {})
            card_brand = card_details.get("card_brand")
            card_last_four = card_details.get("last_4")

            created_at = payment.get("created_at")
            if created_at:
                transaction_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            else:
                transaction_at = datetime.now(timezone.utc)

            line_items: list[NormalizedLineItem] = []

            # Fetch order if exists
            order_id = payment.get("order_id")
            if order_id:
                try:
                    order_resp = await client.get(f"/v2/orders/{order_id}")
                    order_resp.raise_for_status()
                    order = order_resp.json().get("order", {})
                    for item in order.get("line_items", []):
                        quantity = int(item.get("quantity", "1"))
                        base_price = item.get("base_price_money", {}).get("amount", 0)
                        total_money = item.get("total_money", {}).get("amount", 0)
                        line_items.append(
                            NormalizedLineItem(
                                name=item.get("name", "Unknown Item"),
                                quantity=quantity,
                                unit_price_cents=base_price,
                                total_cents=total_money,
                            )
                        )
                except Exception as e:
                    logger.warning("Failed to fetch order %s: %s", order_id, e)

        return NormalizedPayment(
            provider_payment_id=payment_id,
            provider_merchant_id=payment.get("merchant_id", ""),
            amount_cents=amount_cents,
            tax_cents=tax_cents,
            tip_cents=tip_cents,
            card_brand=card_brand,
            card_last_four=card_last_four,
            transaction_at=transaction_at,
            line_items=line_items,
        )

    async def list_locations(self, access_token: str) -> list[LocationInfo]:
        settings = get_settings()
        async with httpx.AsyncClient(
            base_url=settings.square_base_url,
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        ) as client:
            resp = await client.get("/v2/locations")
            resp.raise_for_status()
            locations = resp.json().get("locations", [])

        result = []
        for loc in locations:
            loc_id = loc.get("id")
            if not loc_id:
                continue
            address_parts = []
            addr = loc.get("address", {})
            if addr.get("address_line_1"):
                address_parts.append(addr["address_line_1"])
            if addr.get("locality"):
                address_parts.append(addr["locality"])
            if addr.get("administrative_district_level_1"):
                address_parts.append(addr["administrative_district_level_1"])

            result.append(
                LocationInfo(
                    provider_location_id=loc_id,
                    name=loc.get("name", "Unknown"),
                    address=", ".join(address_parts) if address_parts else None,
                )
            )
        return result

    async def list_devices(self, access_token: str) -> list[DeviceInfo]:
        settings = get_settings()
        async with httpx.AsyncClient(
            base_url=settings.square_base_url,
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        ) as client:
            resp = await client.get("/v2/devices", params={"product_type": "TERMINAL_API"})
            resp.raise_for_status()
            devices = resp.json().get("devices", [])

        return [
            DeviceInfo(
                provider_device_id=dev["id"],
                provider_location_id=dev.get("location_id"),
                name=dev.get("name"),
            )
            for dev in devices
            if dev.get("id")
        ]

    # ── Terminal QR ──────────────────────────────────────────────────────────

    @property
    def supports_terminal_qr(self) -> bool:
        return True

    async def display_receipt_qr(
        self,
        access_token: str,
        device_id: str,
        receipt_token: str,
        merchant_name: str,
    ) -> None:
        settings = get_settings()
        body = {
            "idempotency_key": str(uuid.uuid4()),
            "action": {
                "device_id": device_id,
                "type": "QR_CODE",
                "deadline_duration": "PT5M",
                "qr_code_options": {
                    "title": "Your Digital Receipt",
                    "body": f"Scan to save your receipt from {merchant_name}",
                    "barcode_contents": f"{settings.app_base_url}/r/{receipt_token}",
                },
            },
        }
        async with httpx.AsyncClient(base_url=settings.square_base_url) as client:
            resp = await client.post(
                "/v2/terminals/actions",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json=body,
            )
            resp.raise_for_status()

    # ── Square-specific helpers ──────────────────────────────────────────────

    def get_business_name_from_locations(self, locations: list[LocationInfo]) -> str | None:
        """Extract business name from first location (Square-specific pattern)."""
        # This is used during OAuth callback; Square embeds business_name
        # in location data rather than in the token response.
        return None  # Handled directly in the router via raw API response
