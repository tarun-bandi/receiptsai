import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Merchant, Receipt


@pytest.fixture
async def merchant(db_session: AsyncSession):
    """Create a test merchant."""
    m = Merchant(
        provider="square",
        provider_merchant_id="MERCHANT_123",
        business_name="Test Cafe",
        provider_access_token="test-access-token",
    )
    db_session.add(m)
    await db_session.flush()
    return m


def _make_square_webhook_body(payment_id: str = "PAY_123", merchant_id: str = "MERCHANT_123"):
    return json.dumps({
        "type": "payment.completed",
        "merchant_id": merchant_id,
        "data": {
            "type": "payment",
            "object": {
                "payment": {
                    "id": payment_id,
                    "amount_money": {"amount": 1500, "currency": "USD"},
                    "tax_money": {"amount": 100, "currency": "USD"},
                    "tip_money": {"amount": 200, "currency": "USD"},
                    "card_details": {
                        "card": {
                            "card_brand": "VISA",
                            "last_4": "1234",
                        }
                    },
                    "created_at": "2024-01-15T10:30:00Z",
                }
            },
        },
    }).encode()


class TestSquareWebhook:
    @patch("app.services.providers.square.SquareProvider.verify_webhook", new_callable=AsyncMock, return_value=True)
    @patch("app.services.providers.square.SquareProvider.fetch_full_payment", new_callable=AsyncMock)
    async def test_webhook_creates_receipt(
        self, mock_fetch, mock_verify, client: AsyncClient, merchant, db_session
    ):
        from app.services.providers.base import NormalizedPayment

        mock_fetch.return_value = NormalizedPayment(
            provider_payment_id="PAY_123",
            provider_merchant_id="MERCHANT_123",
            amount_cents=1500,
            tax_cents=100,
            tip_cents=200,
            card_brand="VISA",
            card_last_four="1234",
            transaction_at=datetime(2024, 1, 15, 10, 30, tzinfo=timezone.utc),
            line_items=[],
        )

        resp = await client.post(
            "/api/webhooks/square",
            content=_make_square_webhook_body(),
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    @patch("app.services.providers.square.SquareProvider.verify_webhook", new_callable=AsyncMock, return_value=False)
    async def test_webhook_invalid_signature(self, mock_verify, client: AsyncClient, merchant):
        resp = await client.post(
            "/api/webhooks/square",
            content=_make_square_webhook_body(),
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 403

    @patch("app.services.providers.square.SquareProvider.verify_webhook", new_callable=AsyncMock, return_value=True)
    async def test_webhook_ignores_irrelevant_event(self, mock_verify, client: AsyncClient, merchant):
        body = json.dumps({
            "type": "inventory.count.updated",
            "merchant_id": "MERCHANT_123",
            "data": {},
        }).encode()

        resp = await client.post(
            "/api/webhooks/square",
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "ignored"

    @patch("app.services.providers.square.SquareProvider.verify_webhook", new_callable=AsyncMock, return_value=True)
    async def test_webhook_unknown_merchant(self, mock_verify, client: AsyncClient):
        body = _make_square_webhook_body(merchant_id="UNKNOWN_MERCHANT")
        resp = await client.post(
            "/api/webhooks/square",
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "unknown_merchant"

    @patch("app.services.providers.square.SquareProvider.verify_webhook", new_callable=AsyncMock, return_value=True)
    @patch("app.services.providers.square.SquareProvider.fetch_full_payment", new_callable=AsyncMock)
    async def test_webhook_duplicate_payment(
        self, mock_fetch, mock_verify, client: AsyncClient, merchant, db_session
    ):
        from app.services.providers.base import NormalizedPayment

        mock_fetch.return_value = NormalizedPayment(
            provider_payment_id="PAY_DUP",
            provider_merchant_id="MERCHANT_123",
            amount_cents=1000,
            tax_cents=0,
            tip_cents=0,
            card_brand=None,
            card_last_four=None,
            transaction_at=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )

        # First call creates the receipt
        resp1 = await client.post(
            "/api/webhooks/square",
            content=_make_square_webhook_body(payment_id="PAY_DUP"),
            headers={"Content-Type": "application/json"},
        )
        assert resp1.json()["status"] == "ok"

        # Second call should be duplicate
        resp2 = await client.post(
            "/api/webhooks/square",
            content=_make_square_webhook_body(payment_id="PAY_DUP"),
            headers={"Content-Type": "application/json"},
        )
        assert resp2.json()["status"] == "duplicate"
