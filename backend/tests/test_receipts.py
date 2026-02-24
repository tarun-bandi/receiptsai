import pytest
from datetime import datetime, timezone
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Merchant, Receipt, ReceiptLineItem, User
from app.routers.auth import create_access_token, pwd_context


@pytest.fixture
async def user_and_token(db_session: AsyncSession):
    """Create a user and return (user, access_token)."""
    user = User(
        email="receipts@example.com",
        password_hash=pwd_context.hash("testpass"),
        display_name="Receipt User",
    )
    db_session.add(user)
    await db_session.flush()
    token = create_access_token(user.id)
    return user, token


@pytest.fixture
async def merchant(db_session: AsyncSession):
    m = Merchant(
        provider="square",
        provider_merchant_id="M_1",
        business_name="Test Store",
        provider_access_token="tok",
    )
    db_session.add(m)
    await db_session.flush()
    return m


@pytest.fixture
async def receipt_with_items(db_session: AsyncSession, merchant, user_and_token):
    user, _ = user_and_token
    r = Receipt(
        token="test-token-abc",
        merchant_id=merchant.id,
        user_id=user.id,
        provider="square",
        provider_payment_id="PAY_1",
        amount_cents=2500,
        tax_cents=200,
        tip_cents=300,
        merchant_name="Test Store",
        card_brand="VISA",
        card_last_four="4242",
        transaction_at=datetime(2024, 3, 1, 12, 0, tzinfo=timezone.utc),
    )
    db_session.add(r)
    await db_session.flush()

    item = ReceiptLineItem(
        receipt_id=r.id,
        name="Latte",
        quantity=2,
        unit_price_cents=500,
        total_cents=1000,
    )
    db_session.add(item)
    await db_session.flush()
    return r


@pytest.fixture
async def unclaimed_receipt(db_session: AsyncSession, merchant):
    r = Receipt(
        token="unclaimed-token",
        merchant_id=merchant.id,
        provider="square",
        provider_payment_id="PAY_UNCLAIMED",
        amount_cents=1000,
        tax_cents=0,
        tip_cents=0,
        merchant_name="Test Store",
        transaction_at=datetime(2024, 3, 2, 12, 0, tzinfo=timezone.utc),
    )
    db_session.add(r)
    await db_session.flush()
    return r


class TestListReceipts:
    async def test_list_receipts(self, client: AsyncClient, user_and_token, receipt_with_items):
        _, token = user_and_token
        resp = await client.get("/api/receipts/", headers={
            "Authorization": f"Bearer {token}",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert len(data["receipts"]) == 1
        assert data["receipts"][0]["merchant_name"] == "Test Store"

    async def test_list_receipts_no_auth(self, client: AsyncClient):
        resp = await client.get("/api/receipts/")
        assert resp.status_code == 401


class TestGetByToken:
    async def test_get_by_token(self, client: AsyncClient, receipt_with_items):
        resp = await client.get("/api/receipts/token/test-token-abc")
        assert resp.status_code == 200
        data = resp.json()
        assert data["amount_cents"] == 2500
        assert len(data["line_items"]) == 1
        assert data["line_items"][0]["name"] == "Latte"

    async def test_get_by_token_not_found(self, client: AsyncClient):
        resp = await client.get("/api/receipts/token/nonexistent")
        assert resp.status_code == 404


class TestGetByPaymentId:
    async def test_get_by_payment_id(self, client: AsyncClient, receipt_with_items):
        resp = await client.get("/api/receipts/payment/square/PAY_1")
        assert resp.status_code == 200
        assert resp.json()["merchant_name"] == "Test Store"

    async def test_get_by_payment_id_not_found(self, client: AsyncClient):
        resp = await client.get("/api/receipts/payment/square/NONEXISTENT")
        assert resp.status_code == 404


class TestClaimReceipt:
    async def test_claim_success(self, client: AsyncClient, user_and_token, unclaimed_receipt):
        _, token = user_and_token
        resp = await client.post(
            f"/api/receipts/{unclaimed_receipt.id}/claim",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["claimed_at"] is not None

    async def test_claim_no_auth(self, client: AsyncClient, unclaimed_receipt):
        resp = await client.post(f"/api/receipts/{unclaimed_receipt.id}/claim")
        assert resp.status_code == 401

    async def test_claim_not_found(self, client: AsyncClient, user_and_token):
        _, token = user_and_token
        fake_id = str(uuid4())
        resp = await client.post(
            f"/api/receipts/{fake_id}/claim",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 404
