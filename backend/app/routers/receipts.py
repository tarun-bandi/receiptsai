import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.db.database import get_db
from app.models.models import Receipt, User
from app.routers.auth import get_current_user
from app.schemas.schemas import ReceiptListResponse, ReceiptResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/receipts", tags=["receipts"])


@router.get("/", response_model=ReceiptListResponse)
async def list_receipts(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Count total receipts for this user
    count_result = await db.execute(
        select(func.count()).select_from(Receipt).where(
            Receipt.user_id == current_user.id
        )
    )
    total = count_result.scalar_one()

    # Fetch paginated receipts with line items
    offset = (page - 1) * per_page
    result = await db.execute(
        select(Receipt)
        .options(selectinload(Receipt.line_items))
        .where(Receipt.user_id == current_user.id)
        .order_by(Receipt.transaction_at.desc())
        .offset(offset)
        .limit(per_page)
    )
    receipts = result.scalars().all()

    return ReceiptListResponse(
        receipts=[ReceiptResponse.model_validate(r) for r in receipts],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/token/{token}", response_model=ReceiptResponse)
async def get_receipt_by_token(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """Get receipt by QR token. No auth required - this is what the QR code links to."""
    result = await db.execute(
        select(Receipt)
        .options(selectinload(Receipt.line_items))
        .where(Receipt.token == token)
    )
    receipt = result.scalar_one_or_none()
    if receipt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found",
        )
    return receipt


@router.get("/payment/{provider}/{payment_id}", response_model=ReceiptResponse)
async def get_receipt_by_payment_id(
    provider: str,
    payment_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Look up receipt by provider and payment ID. Used by demo script for polling."""
    result = await db.execute(
        select(Receipt)
        .options(selectinload(Receipt.line_items))
        .where(
            Receipt.provider == provider,
            Receipt.provider_payment_id == payment_id,
        )
    )
    receipt = result.scalar_one_or_none()
    if receipt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found",
        )
    return receipt


@router.post("/{receipt_id}/claim", response_model=ReceiptResponse)
async def claim_receipt(
    receipt_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Associate a receipt with the current user."""
    result = await db.execute(
        select(Receipt)
        .options(selectinload(Receipt.line_items))
        .where(Receipt.id == receipt_id)
    )
    receipt = result.scalar_one_or_none()
    if receipt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found",
        )

    if receipt.user_id is not None and receipt.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Receipt already claimed by another user",
        )

    receipt.user_id = current_user.id
    receipt.claimed_at = datetime.now(timezone.utc)
    await db.flush()

    return receipt


@router.get("/{receipt_id}/pdf")
async def get_receipt_pdf(
    receipt_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Redirect to the Supabase public URL for the receipt PDF."""
    result = await db.execute(select(Receipt).where(Receipt.id == receipt_id))
    receipt = result.scalar_one_or_none()
    if receipt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found",
        )

    if receipt.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this receipt",
        )

    if not receipt.pdf_s3_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF not available for this receipt",
        )

    settings = get_settings()
    pdf_url = f"{settings.supabase_url}/storage/v1/object/public/{settings.supabase_storage_bucket}/{receipt.pdf_s3_key}"
    return RedirectResponse(url=pdf_url, status_code=302)


@router.get("/{receipt_id}", response_model=ReceiptResponse)
async def get_receipt(
    receipt_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get receipt detail. Requires auth and must be owner."""
    result = await db.execute(
        select(Receipt)
        .options(selectinload(Receipt.line_items))
        .where(Receipt.id == receipt_id)
    )
    receipt = result.scalar_one_or_none()
    if receipt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Receipt not found",
        )

    if receipt.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this receipt",
        )

    return receipt
