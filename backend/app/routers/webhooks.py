import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.database import get_db
from app.models.models import Merchant, Receipt, ReceiptLineItem
from app.services.providers import ProviderType, get_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


async def _handle_webhook(
    provider_type: ProviderType,
    request: Request,
    db: AsyncSession,
) -> dict:
    provider = get_provider(provider_type)

    # Read raw body
    body = await request.body()
    headers = dict(request.headers)
    request_url = str(request.url)

    # Verify signature
    if not await provider.verify_webhook(body, headers, request_url):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook signature",
        )

    # Parse into normalized payment (or None to ignore)
    normalized = await provider.parse_webhook(body)
    if normalized is None:
        logger.info("Ignoring webhook event for provider %s", provider_type.value)
        return {"status": "ignored"}

    # Check duplicate
    existing = await db.execute(
        select(Receipt).where(
            Receipt.provider == provider_type.value,
            Receipt.provider_payment_id == normalized.provider_payment_id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        logger.info(
            "Receipt already exists for %s payment %s, skipping",
            provider_type.value,
            normalized.provider_payment_id,
        )
        return {"status": "duplicate"}

    # Find merchant
    result = await db.execute(
        select(Merchant).where(
            Merchant.provider == provider_type.value,
            Merchant.provider_merchant_id == normalized.provider_merchant_id,
        )
    )
    merchant = result.scalar_one_or_none()
    if merchant is None:
        logger.warning(
            "Unknown %s merchant %s in webhook",
            provider_type.value,
            normalized.provider_merchant_id,
        )
        return {"status": "unknown_merchant"}

    try:
        # Fetch full payment details (enriches with line items, etc.)
        full_payment = await provider.fetch_full_payment(
            merchant.provider_access_token, normalized.provider_payment_id
        )

        # Generate unique token for QR code
        receipt_token = str(uuid.uuid4())

        # Create receipt
        receipt = Receipt(
            token=receipt_token,
            merchant_id=merchant.id,
            provider=provider_type.value,
            provider_payment_id=full_payment.provider_payment_id,
            amount_cents=full_payment.amount_cents,
            tax_cents=full_payment.tax_cents,
            tip_cents=full_payment.tip_cents,
            merchant_name=merchant.business_name,
            card_brand=full_payment.card_brand,
            card_last_four=full_payment.card_last_four,
            transaction_at=full_payment.transaction_at,
        )
        db.add(receipt)
        await db.flush()

        # Create line items
        for item in full_payment.line_items:
            line_item = ReceiptLineItem(
                receipt_id=receipt.id,
                name=item.name,
                quantity=item.quantity,
                unit_price_cents=item.unit_price_cents,
                total_cents=item.total_cents,
            )
            db.add(line_item)

        await db.flush()

        # Generate PDF
        try:
            from app.services.receipt_generator import ReceiptPDFGenerator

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

        # Display QR code on terminal if supported and merchant has a default device
        if provider.supports_terminal_qr and merchant.default_device_id:
            try:
                await provider.display_receipt_qr(
                    access_token=merchant.provider_access_token,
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
        logger.error(
            "Failed to process %s payment webhook for %s: %s",
            provider_type.value,
            normalized.provider_payment_id,
            e,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process webhook",
        )

    return {"status": "ok"}


@router.post("/square")
async def square_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    return await _handle_webhook(ProviderType.SQUARE, request, db)
