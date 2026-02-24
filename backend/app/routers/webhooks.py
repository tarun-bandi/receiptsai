import hashlib
import hmac
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import get_db
from app.models.models import Merchant, Receipt, ReceiptLineItem
from app.schemas.schemas import SquareWebhookPayload
from app.services.square_client import SquareClient
from app.services.square_terminal import display_qr_code

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


def _verify_signature(body: bytes, signature: str | None, key: str, notification_url: str) -> bool:
    """Verify Square webhook signature using HMAC-SHA256.

    Square computes: Base64(HMAC-SHA256(signature_key, notification_url + body))
    """
    if not key:
        logger.warning("Square webhook signature key not configured, skipping verification")
        return True
    if not signature:
        return False
    import base64
    payload = notification_url.encode("utf-8") + body
    expected = base64.b64encode(
        hmac.new(
            key.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).digest()
    ).decode("utf-8")
    return hmac.compare_digest(expected, signature)


@router.post("/square")
async def square_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()

    # Read raw body for signature verification
    body = await request.body()
    signature = request.headers.get("x-square-hmacsha256-signature")

    notification_url = str(request.url)
    if not _verify_signature(body, signature, settings.square_webhook_signature_key, notification_url):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook signature",
        )

    # Parse payload
    try:
        payload = SquareWebhookPayload.model_validate_json(body)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook payload",
        )

    # Only handle payment events
    if payload.type not in ("payment.updated", "payment.completed"):
        logger.info("Ignoring webhook event type: %s", payload.type)
        return {"status": "ignored"}

    # Extract payment_id from event data
    payment_data = payload.data.get("object", {}).get("payment", {})
    payment_id = payment_data.get("id")
    if not payment_id:
        logger.warning("No payment_id in webhook payload")
        return {"status": "ignored"}

    # Check if receipt already exists for this payment
    existing = await db.execute(
        select(Receipt).where(Receipt.square_payment_id == payment_id)
    )
    if existing.scalar_one_or_none() is not None:
        logger.info("Receipt already exists for payment %s, skipping", payment_id)
        return {"status": "duplicate"}

    # Find merchant by square_merchant_id
    result = await db.execute(
        select(Merchant).where(Merchant.square_merchant_id == payload.merchant_id)
    )
    merchant = result.scalar_one_or_none()
    if merchant is None:
        logger.warning("Unknown merchant %s in webhook", payload.merchant_id)
        return {"status": "unknown_merchant"}

    # Create Square client with merchant's access token
    client = SquareClient(merchant.square_access_token)
    try:
        # Fetch full payment details
        payment_response = await client.get_payment(payment_id)
        payment = payment_response.get("payment", {})

        amount_money = payment.get("amount_money", {})
        amount_cents = amount_money.get("amount", 0)

        tax_money = payment.get("tax_money", {})
        tax_cents = tax_money.get("amount", 0)

        tip_money = payment.get("tip_money", {})
        tip_cents = tip_money.get("amount", 0)

        card_details = payment.get("card_details", {}).get("card", {})
        card_brand = card_details.get("card_brand")
        card_last_four = card_details.get("last_4")

        transaction_at_str = payment.get("created_at")
        if transaction_at_str:
            transaction_at = datetime.fromisoformat(transaction_at_str.replace("Z", "+00:00"))
        else:
            transaction_at = datetime.now(timezone.utc)

        # Generate unique token for QR code
        receipt_token = str(uuid.uuid4())

        # Create receipt
        receipt = Receipt(
            token=receipt_token,
            merchant_id=merchant.id,
            square_payment_id=payment_id,
            amount_cents=amount_cents,
            tax_cents=tax_cents,
            tip_cents=tip_cents,
            merchant_name=merchant.business_name,
            card_brand=card_brand,
            card_last_four=card_last_four,
            transaction_at=transaction_at,
        )
        db.add(receipt)
        await db.flush()

        # Fetch order details if order_id exists and create line items
        order_id = payment.get("order_id")
        if order_id:
            try:
                order_response = await client.get_order(order_id)
                order = order_response.get("order", {})
                line_items_data = order.get("line_items", [])

                for item in line_items_data:
                    quantity = int(item.get("quantity", "1"))
                    base_price = item.get("base_price_money", {}).get("amount", 0)
                    total_money = item.get("total_money", {}).get("amount", 0)

                    line_item = ReceiptLineItem(
                        receipt_id=receipt.id,
                        name=item.get("name", "Unknown Item"),
                        quantity=quantity,
                        unit_price_cents=base_price,
                        total_cents=total_money,
                    )
                    db.add(line_item)
            except Exception as e:
                logger.warning("Failed to fetch order %s: %s", order_id, e)

        await db.flush()

        # Generate PDF
        try:
            from app.services.receipt_generator import ReceiptPDFGenerator

            # Fetch line items for the receipt
            from sqlalchemy.orm import selectinload
            result = await db.execute(
                select(Receipt)
                .options(selectinload(Receipt.line_items))
                .where(Receipt.id == receipt.id)
            )
            receipt_with_items = result.scalar_one()

            pdf_gen = ReceiptPDFGenerator()
            pdf_key = pdf_gen.generate_and_upload(
                receipt_with_items, receipt_with_items.line_items
            )
            receipt.pdf_s3_key = pdf_key
            await db.flush()
        except Exception as e:
            logger.warning("Failed to generate PDF for receipt %s: %s", receipt.id, e)

        # Display QR code on terminal if merchant has a default device
        if merchant.default_device_id:
            try:
                await display_qr_code(
                    access_token=merchant.square_access_token,
                    device_id=merchant.default_device_id,
                    receipt_token=receipt_token,
                    merchant_name=merchant.business_name,
                )
            except Exception as e:
                logger.warning(
                    "Failed to display QR code on device %s: %s",
                    merchant.default_device_id,
                    e,
                )

    except Exception as e:
        logger.error("Failed to process payment webhook for %s: %s", payment_id, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process webhook",
        )
    finally:
        await client.close()

    return {"status": "ok"}
