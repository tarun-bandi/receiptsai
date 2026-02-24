import httpx

from app.config import get_settings


class SquareClient:
    """Async wrapper around the Square API using httpx."""

    def __init__(self, access_token: str):
        settings = get_settings()
        self.access_token = access_token
        self.client = httpx.AsyncClient(
            base_url=settings.square_base_url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
        )

    async def get_payment(self, payment_id: str) -> dict:
        """Retrieve a single payment by ID."""
        response = await self.client.get(f"/v2/payments/{payment_id}")
        response.raise_for_status()
        return response.json()

    async def get_order(self, order_id: str) -> dict:
        """Retrieve a single order by ID."""
        response = await self.client.get(f"/v2/orders/{order_id}")
        response.raise_for_status()
        return response.json()

    async def list_locations(self) -> list[dict]:
        """List all locations for the merchant."""
        response = await self.client.get("/v2/locations")
        response.raise_for_status()
        return response.json()

    async def list_devices(self) -> list[dict]:
        """List all Terminal API devices."""
        response = await self.client.get(
            "/v2/devices",
            params={"product_type": "TERMINAL_API"},
        )
        response.raise_for_status()
        return response.json()

    async def close(self):
        """Close the underlying httpx client."""
        await self.client.aclose()
