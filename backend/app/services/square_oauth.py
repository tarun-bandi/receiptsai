from urllib.parse import urlencode

import httpx

from app.config import get_settings

SCOPES = [
    "PAYMENTS_READ",
    "ORDERS_READ",
    "MERCHANT_PROFILE_READ",
    "DEVICE_CREDENTIAL_MANAGEMENT",
]


def get_authorize_url(state: str) -> str:
    """Build the Square OAuth authorization URL."""
    settings = get_settings()
    params = {
        "client_id": settings.square_application_id,
        "scope": " ".join(SCOPES),
        "session": "false",
        "state": state,
    }
    return f"{settings.square_base_url}/oauth2/authorize?{urlencode(params)}"


async def exchange_code(code: str) -> dict:
    """Exchange an authorization code for access and refresh tokens."""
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
        return response.json()


async def refresh_token(refresh_token: str) -> dict:
    """Use a refresh token to obtain a new access token."""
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
        return response.json()
