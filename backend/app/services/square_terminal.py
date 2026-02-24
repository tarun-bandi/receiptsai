import uuid

import httpx

from app.config import get_settings


async def display_qr_code(
    access_token: str,
    device_id: str,
    receipt_token: str,
    merchant_name: str,
) -> dict:
    """Send a QR code display action to a Square Terminal device."""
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
        response = await client.post(
            "/v2/terminals/actions",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        response.raise_for_status()
        return response.json()
