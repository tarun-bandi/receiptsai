import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.models import Merchant, MerchantLocation, TerminalDevice
from app.redis_client import get_redis
from app.services.providers import ProviderType, get_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/merchants", tags=["merchants"])

OAUTH_STATE_TTL = 600  # 10 minutes


@router.get("/{provider}/authorize")
async def authorize(provider: str):
    """Generate state and redirect to provider OAuth URL."""
    try:
        provider_type = ProviderType(provider)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {provider}",
        )

    pos = get_provider(provider_type)
    state = str(uuid.uuid4())

    r = get_redis()
    await r.set(f"oauth_state:{state}", provider_type.value, ex=OAUTH_STATE_TTL)

    authorize_url = pos.get_authorize_url(state)
    return RedirectResponse(url=authorize_url)


@router.get("/{provider}/callback", response_class=HTMLResponse)
async def callback(
    provider: str,
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Exchange code for tokens, create/update Merchant, fetch locations and devices."""
    try:
        provider_type = ProviderType(provider)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported provider: {provider}",
        )

    # Validate state from Redis
    r = get_redis()
    stored_provider = await r.get(f"oauth_state:{state}")
    if stored_provider is None or stored_provider != provider_type.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OAuth state",
        )
    await r.delete(f"oauth_state:{state}")

    pos = get_provider(provider_type)

    # Exchange code for tokens
    try:
        oauth_result = await pos.exchange_code(code)
    except Exception as e:
        logger.error("Failed to exchange %s OAuth code: %s", provider, e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to exchange authorization code with {provider}",
        )

    # Create or update merchant
    result = await db.execute(
        select(Merchant).where(
            Merchant.provider == provider_type.value,
            Merchant.provider_merchant_id == oauth_result.provider_merchant_id,
        )
    )
    merchant = result.scalar_one_or_none()

    if merchant is None:
        merchant = Merchant(
            provider=provider_type.value,
            provider_merchant_id=oauth_result.provider_merchant_id,
            business_name=oauth_result.business_name or oauth_result.provider_merchant_id,
            provider_access_token=oauth_result.access_token,
            provider_refresh_token=oauth_result.refresh_token,
            token_expires_at=oauth_result.expires_at,
        )
        db.add(merchant)
    else:
        merchant.provider_access_token = oauth_result.access_token
        merchant.provider_refresh_token = oauth_result.refresh_token
        if oauth_result.expires_at:
            merchant.token_expires_at = oauth_result.expires_at

    await db.flush()

    # Fetch locations and devices using the provider
    try:
        locations = await pos.list_locations(oauth_result.access_token)

        # Update business name from first location if not set from OAuth
        if locations and merchant.business_name == oauth_result.provider_merchant_id:
            merchant.business_name = locations[0].name

        for loc in locations:
            existing = await db.execute(
                select(MerchantLocation).where(
                    MerchantLocation.provider_location_id == loc.provider_location_id,
                    MerchantLocation.merchant_id == merchant.id,
                )
            )
            if existing.scalar_one_or_none() is None:
                location = MerchantLocation(
                    merchant_id=merchant.id,
                    provider_location_id=loc.provider_location_id,
                    name=loc.name,
                    address=loc.address,
                )
                db.add(location)

        await db.flush()

        # Fetch devices
        devices = await pos.list_devices(oauth_result.access_token)

        for dev in devices:
            existing = await db.execute(
                select(TerminalDevice).where(
                    TerminalDevice.provider_device_id == dev.provider_device_id,
                    TerminalDevice.merchant_id == merchant.id,
                )
            )
            if existing.scalar_one_or_none() is None:
                # Try to match device to a location
                location_id_value = None
                if dev.provider_location_id:
                    loc_result = await db.execute(
                        select(MerchantLocation).where(
                            MerchantLocation.provider_location_id == dev.provider_location_id,
                            MerchantLocation.merchant_id == merchant.id,
                        )
                    )
                    loc_record = loc_result.scalar_one_or_none()
                    if loc_record:
                        location_id_value = loc_record.id

                device = TerminalDevice(
                    merchant_id=merchant.id,
                    location_id=location_id_value,
                    provider_device_id=dev.provider_device_id,
                    name=dev.name,
                )
                db.add(device)

                # Set first device as default if merchant has none
                if merchant.default_device_id is None:
                    merchant.default_device_id = dev.provider_device_id

    except Exception as e:
        logger.warning("Failed to fetch locations/devices from %s: %s", provider, e)

    provider_display = provider.title()
    return HTMLResponse(
        content=f"""
        <html>
            <head><title>ReceiptsAI - Connected</title></head>
            <body style="font-family: system-ui; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0;">
                <div style="text-align: center;">
                    <h1>Successfully Connected!</h1>
                    <p>Your {provider_display} account has been linked to ReceiptsAI.</p>
                    <p>You can close this window.</p>
                </div>
            </body>
        </html>
        """,
        status_code=200,
    )
