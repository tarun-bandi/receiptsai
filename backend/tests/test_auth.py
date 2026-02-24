import pytest
from httpx import AsyncClient


@pytest.fixture
async def registered_user(client: AsyncClient):
    """Register a user and return the response data."""
    resp = await client.post("/api/auth/register", json={
        "email": "test@example.com",
        "password": "testpass123",
        "display_name": "Test User",
    })
    assert resp.status_code == 200
    return resp.json()


class TestRegister:
    async def test_register_success(self, client: AsyncClient):
        resp = await client.post("/api/auth/register", json={
            "email": "new@example.com",
            "password": "securepass",
            "display_name": "New User",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_register_duplicate_email(self, client: AsyncClient, registered_user):
        resp = await client.post("/api/auth/register", json={
            "email": "test@example.com",
            "password": "anotherpass",
        })
        assert resp.status_code == 400
        assert "already registered" in resp.json()["detail"]

    async def test_register_short_password(self, client: AsyncClient):
        resp = await client.post("/api/auth/register", json={
            "email": "short@example.com",
            "password": "short",
        })
        assert resp.status_code == 422

    async def test_register_invalid_email(self, client: AsyncClient):
        resp = await client.post("/api/auth/register", json={
            "email": "not-an-email",
            "password": "securepass",
        })
        assert resp.status_code == 422


class TestLogin:
    async def test_login_success(self, client: AsyncClient, registered_user):
        resp = await client.post("/api/auth/login", json={
            "email": "test@example.com",
            "password": "testpass123",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_login_wrong_password(self, client: AsyncClient, registered_user):
        resp = await client.post("/api/auth/login", json={
            "email": "test@example.com",
            "password": "wrongpass",
        })
        assert resp.status_code == 401

    async def test_login_nonexistent_user(self, client: AsyncClient):
        resp = await client.post("/api/auth/login", json={
            "email": "ghost@example.com",
            "password": "testpass123",
        })
        assert resp.status_code == 401


class TestTokenRefresh:
    async def test_refresh_success(self, client: AsyncClient, registered_user):
        refresh = registered_user["refresh_token"]
        resp = await client.post("/api/auth/refresh", json={
            "refresh_token": refresh,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["access_token"] != registered_user["access_token"]

    async def test_refresh_invalid_token(self, client: AsyncClient):
        resp = await client.post("/api/auth/refresh", json={
            "refresh_token": "invalid.token.here",
        })
        assert resp.status_code == 401


class TestMe:
    async def test_me_success(self, client: AsyncClient, registered_user):
        token = registered_user["access_token"]
        resp = await client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {token}",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == "test@example.com"
        assert data["display_name"] == "Test User"

    async def test_me_no_auth(self, client: AsyncClient):
        resp = await client.get("/api/auth/me")
        assert resp.status_code == 401


class TestLogout:
    async def test_logout_success(self, client: AsyncClient, registered_user):
        token = registered_user["access_token"]
        resp = await client.post("/api/auth/logout", headers={
            "Authorization": f"Bearer {token}",
        })
        assert resp.status_code == 200

        # Token should now be blacklisted
        resp2 = await client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {token}",
        })
        assert resp2.status_code == 401


class TestForgotPassword:
    async def test_forgot_password_existing_email(self, client: AsyncClient, registered_user):
        resp = await client.post("/api/auth/forgot-password", json={
            "email": "test@example.com",
        })
        assert resp.status_code == 200

    async def test_forgot_password_unknown_email(self, client: AsyncClient):
        resp = await client.post("/api/auth/forgot-password", json={
            "email": "unknown@example.com",
        })
        # Should still return 200 to prevent email enumeration
        assert resp.status_code == 200
