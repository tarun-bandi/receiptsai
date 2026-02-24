import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone

import pytest

from app.services.providers.square import SquareProvider


@pytest.fixture
def provider():
    return SquareProvider()


class TestParseWebhook:
    async def test_payment_completed(self, provider):
        body = json.dumps({
            "type": "payment.completed",
            "merchant_id": "M_ABC",
            "data": {
                "type": "payment",
                "object": {
                    "payment": {
                        "id": "PAY_XYZ",
                        "amount_money": {"amount": 3000, "currency": "USD"},
                        "tax_money": {"amount": 250, "currency": "USD"},
                        "tip_money": {"amount": 500, "currency": "USD"},
                        "card_details": {
                            "card": {
                                "card_brand": "MASTERCARD",
                                "last_4": "5678",
                            }
                        },
                        "created_at": "2024-06-01T15:00:00Z",
                    }
                },
            },
        }).encode()

        result = await provider.parse_webhook(body)
        assert result is not None
        assert result.provider_payment_id == "PAY_XYZ"
        assert result.provider_merchant_id == "M_ABC"
        assert result.amount_cents == 3000
        assert result.tax_cents == 250
        assert result.tip_cents == 500
        assert result.card_brand == "MASTERCARD"
        assert result.card_last_four == "5678"

    async def test_payment_updated(self, provider):
        body = json.dumps({
            "type": "payment.updated",
            "merchant_id": "M_1",
            "data": {
                "object": {
                    "payment": {
                        "id": "PAY_1",
                        "amount_money": {"amount": 100},
                        "created_at": "2024-01-01T00:00:00Z",
                    }
                },
            },
        }).encode()

        result = await provider.parse_webhook(body)
        assert result is not None
        assert result.provider_payment_id == "PAY_1"

    async def test_irrelevant_event_returns_none(self, provider):
        body = json.dumps({
            "type": "inventory.count.updated",
            "merchant_id": "M_1",
            "data": {},
        }).encode()

        result = await provider.parse_webhook(body)
        assert result is None

    async def test_missing_payment_id_returns_none(self, provider):
        body = json.dumps({
            "type": "payment.completed",
            "merchant_id": "M_1",
            "data": {"object": {"payment": {}}},
        }).encode()

        result = await provider.parse_webhook(body)
        assert result is None


class TestVerifyWebhook:
    async def test_valid_signature(self, provider, monkeypatch):
        key = "test-webhook-key"

        class FakeSettings:
            square_webhook_signature_key = key

        monkeypatch.setattr("app.services.providers.square.get_settings", lambda: FakeSettings())

        request_url = "https://example.com/api/webhooks/square"
        body = b'{"type":"payment.completed"}'
        payload = request_url.encode("utf-8") + body
        expected_sig = base64.b64encode(
            hmac.new(key.encode("utf-8"), payload, hashlib.sha256).digest()
        ).decode("utf-8")

        headers = {"x-square-hmacsha256-signature": expected_sig}
        result = await provider.verify_webhook(body, headers, request_url)
        assert result is True

    async def test_invalid_signature(self, provider, monkeypatch):
        class FakeSettings:
            square_webhook_signature_key = "test-key"

        monkeypatch.setattr("app.services.providers.square.get_settings", lambda: FakeSettings())

        result = await provider.verify_webhook(
            b"body", {"x-square-hmacsha256-signature": "bad-sig"}, "https://example.com"
        )
        assert result is False

    async def test_missing_signature_header(self, provider, monkeypatch):
        class FakeSettings:
            square_webhook_signature_key = "test-key"

        monkeypatch.setattr("app.services.providers.square.get_settings", lambda: FakeSettings())

        result = await provider.verify_webhook(b"body", {}, "https://example.com")
        assert result is False

    async def test_no_key_configured_passes(self, provider, monkeypatch):
        class FakeSettings:
            square_webhook_signature_key = ""

        monkeypatch.setattr("app.services.providers.square.get_settings", lambda: FakeSettings())

        result = await provider.verify_webhook(b"body", {}, "https://example.com")
        assert result is True
