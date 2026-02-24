import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import get_db
from app.models.models import Merchant, MerchantLocation, TerminalDevice
from app.services import square_oauth
from app.services.square_client import SquareClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/merchants", tags=["merchants"])

# Simple in-memory state store for OAuth CSRF protection
_oauth_states: dict[str, bool] = {}


@router.get("/authorize")
async def authorize():
    """Generate state and redirect to Square OAuth URL."""
    state = str(uuid.uuid4())
    _oauth_states[state] = True
    authorize_url = square_oauth.get_authorize_url(state)
    return RedirectResponse(url=authorize_url)


@router.get("/callback", response_class=HTMLResponse)
async def callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Exchange code for tokens, create/update Merchant, fetch locations and devices."""
    # Validate state
    if state not in _oauth_states:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OAuth state",
        )
    del _oauth_states[state]

    # Exchange code for tokens
    try:
        token_data = await square_oauth.exchange_code(code)
    except Exception as e:
        logger.error("Failed to exchange Square OAuth code: %s", e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to exchange authorization code with Square",
        )

    access_token = token_data.get("access_token")
    refresh_token = token_data.get("refresh_token")
    merchant_id = token_data.get("merchant_id")
    expires_at = token_data.get("expires_at")

    if not access_token or not merchant_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid token response from Square",
        )

    # Create or update merchant
    result = await db.execute(
        select(Merchant).where(Merchant.square_merchant_id == merchant_id)
    )
    merchant = result.scalar_one_or_none()

    if merchant is None:
        merchant = Merchant(
            square_merchant_id=merchant_id,
            business_name=merchant_id,  # Will be updated below
            square_access_token=access_token,
            square_refresh_token=refresh_token,
        )
        db.add(merchant)
    else:
        merchant.square_access_token = access_token
        merchant.square_refresh_token = refresh_token

    await db.flush()

    # Fetch locations and devices using the Square API
    client = SquareClient(access_token)
    try:
        # Fetch locations
        locations_data = await client.list_locations()
        locations = locations_data.get("locations", [])

        if locations:
            # Update business name from first location
            merchant.business_name = locations[0].get("business_name", merchant_id)

        for loc in locations:
            square_location_id = loc.get("id")
            if not square_location_id:
                continue

            existing = await db.execute(
                select(MerchantLocation).where(
                    MerchantLocation.square_location_id == square_location_id,
                    MerchantLocation.merchant_id == merchant.id,
                )
            )
            if existing.scalar_one_or_none() is None:
                address_parts = []
                addr = loc.get("address", {})
                if addr.get("address_line_1"):
                    address_parts.append(addr["address_line_1"])
                if addr.get("locality"):
                    address_parts.append(addr["locality"])
                if addr.get("administrative_district_level_1"):
                    address_parts.append(addr["administrative_district_level_1"])

                location = MerchantLocation(
                    merchant_id=merchant.id,
                    square_location_id=square_location_id,
                    name=loc.get("name", "Unknown"),
                    address=", ".join(address_parts) if address_parts else None,
                )
                db.add(location)

        await db.flush()

        # Fetch devices
        devices_data = await client.list_devices()
        devices = devices_data.get("devices", [])

        for dev in devices:
            square_device_id = dev.get("id")
            if not square_device_id:
                continue

            existing = await db.execute(
                select(TerminalDevice).where(
                    TerminalDevice.square_device_id == square_device_id,
                    TerminalDevice.merchant_id == merchant.id,
                )
            )
            if existing.scalar_one_or_none() is None:
                # Try to match device to a location
                location_id_value = None
                device_location_id = dev.get("location_id")
                if device_location_id:
                    loc_result = await db.execute(
                        select(MerchantLocation).where(
                            MerchantLocation.square_location_id == device_location_id,
                            MerchantLocation.merchant_id == merchant.id,
                        )
                    )
                    loc_record = loc_result.scalar_one_or_none()
                    if loc_record:
                        location_id_value = loc_record.id

                device = TerminalDevice(
                    merchant_id=merchant.id,
                    location_id=location_id_value,
                    square_device_id=square_device_id,
                    name=dev.get("name"),
                )
                db.add(device)

                # Set first device as default if merchant has none
                if merchant.default_device_id is None:
                    merchant.default_device_id = square_device_id

    except Exception as e:
        logger.warning("Failed to fetch locations/devices from Square: %s", e)
    finally:
        await client.close()

    return HTMLResponse(
        content="""
        <html>
            <head><title>ReceiptsAI - Connected</title></head>
            <body style="font-family: system-ui; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0;">
                <div style="text-align: center;">
                    <h1>Successfully Connected!</h1>
                    <p>Your Square account has been linked to ReceiptsAI.</p>
                    <p>You can close this window.</p>
                </div>
            </body>
        </html>
        """,
        status_code=200,
    )
