# backend/tests/test_auth.py
"""
Authentication and authorization test suite
"""
import pytest
from httpx import AsyncClient
from faker import Faker
import jwt
from datetime import datetime, timezone, timedelta

fake = Faker()


@pytest.mark.asyncio
class TestAuthentication:
    """Test user registration, login, and token validation."""

    async def test_user_registration_success(self, client: AsyncClient):
        """Test successful user registration."""
        user_data = {
            "name": fake.name(),
            "email": fake.email(),
            "password": fake.password(length=12),
            "organization": fake.company()
        }

        response = await client.post("/api/auth/register", json=user_data)
        assert response.status_code == 200

        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == user_data["email"]
        assert data["user"]["name"] == user_data["name"]
        assert data["user"]["organization"] == user_data["organization"]
        assert "id" in data["user"]
        assert data["user"]["wo_count"] == 0
        assert data["user"]["is_pro"] is False

    async def test_user_registration_duplicate_email(self, client: AsyncClient, test_user):
        """Test registration with existing email fails."""
        duplicate_data = {
            "name": fake.name(),
            "email": test_user["email"],  # Already exists
            "password": fake.password(length=12)
        }

        response = await client.post("/api/auth/register", json=duplicate_data)
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()

    async def test_user_registration_invalid_email(self, client: AsyncClient):
        """Test registration with invalid email format."""
        invalid_data = {
            "name": fake.name(),
            "email": "not-an-email",
            "password": fake.password(length=12)
        }

        response = await client.post("/api/auth/register", json=invalid_data)
        assert response.status_code == 422  # Pydantic validation error

    async def test_user_login_success(self, client: AsyncClient, test_user):
        """Test successful login with valid credentials."""
        login_data = {
            "email": test_user["email"],
            "password": test_user["password"]
        }

        response = await client.post("/api/auth/login", json=login_data)
        assert response.status_code == 200

        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == test_user["email"]

    async def test_user_login_wrong_password(self, client: AsyncClient, test_user):
        """Test login fails with wrong password."""
        login_data = {
            "email": test_user["email"],
            "password": "WrongPassword123!"
        }

        response = await client.post("/api/auth/login", json=login_data)
        assert response.status_code == 401
        assert "invalid credentials" in response.json()["detail"].lower()

    async def test_user_login_nonexistent_email(self, client: AsyncClient):
        """Test login fails with non-existent email."""
        login_data = {
            "email": "nonexistent@example.com",
            "password": "SomePassword123!"
        }

        response = await client.post("/api/auth/login", json=login_data)
        assert response.status_code == 401

    async def test_get_current_user_with_valid_token(self, auth_client: AsyncClient):
        """Test /api/auth/me with valid token."""
        response = await auth_client.get("/api/auth/me")
        assert response.status_code == 200

        data = response.json()
        assert "id" in data
        assert "email" in data
        assert "name" in data

    async def test_get_current_user_without_token(self, client: AsyncClient):
        """Test /api/auth/me without authentication fails."""
        response = await client.get("/api/auth/me")
        assert response.status_code == 403  # No Authorization header

    async def test_get_current_user_with_invalid_token(self, client: AsyncClient):
        """Test /api/auth/me with malformed token."""
        headers = {"Authorization": "Bearer invalid-token-12345"}
        response = await client.get("/api/auth/me", headers=headers)
        assert response.status_code == 401

    async def test_get_current_user_with_expired_token(self, client: AsyncClient, jwt_secret):
        """Test /api/auth/me with expired token."""
        payload = {
            "sub": "test-user-id",
            "email": "test@example.com",
            "exp": datetime.now(timezone.utc) - timedelta(hours=1)  # Expired
        }
        expired_token = jwt.encode(payload, jwt_secret, algorithm="HS256")

        headers = {"Authorization": f"Bearer {expired_token}"}
        response = await client.get("/api/auth/me", headers=headers)
        assert response.status_code == 401
        assert "expired" in response.json()["detail"].lower()

    async def test_jwt_token_structure(self, client: AsyncClient, test_user):
        """Test JWT token contains correct claims."""
        login_data = {
            "email": test_user["email"],
            "password": test_user["password"]
        }

        response = await client.post("/api/auth/login", json=login_data)
        token = response.json()["access_token"]

        # Decode without verification (just to inspect structure)
        decoded = jwt.decode(token, options={"verify_signature": False})

        assert "sub" in decoded  # User ID
        assert "email" in decoded
        assert "exp" in decoded  # Expiration
        assert decoded["email"] == test_user["email"]

    async def test_password_hashing_security(self, db):
        """Test that passwords are hashed, not stored in plain text."""
        from server import hash_password

        password = "MySecurePassword123!"
        hashed = hash_password(password)

        # Hashed password should be different from plain password
        assert hashed != password

        # bcrypt hashes start with $2b$ or $2a$
        assert hashed.startswith("$2b$") or hashed.startswith("$2a$")

        # Same password hashed twice should produce different hashes (due to salt)
        hashed2 = hash_password(password)
        assert hashed != hashed2


@pytest.mark.asyncio
class TestRateLimiting:
    """Test rate limiting on authentication endpoints."""

    async def test_login_rate_limit_enforcement(self, client: AsyncClient):
        """Test that excessive login attempts are rate limited."""
        login_data = {
            "email": "ratelimit@test.com",
            "password": "wrongpassword"
        }

        # Make requests up to the limit (5 per minute for auth endpoints)
        for i in range(6):
            response = await client.post("/api/auth/login", json=login_data)

            if i < 5:
                # First 5 should go through (will fail auth, but not rate limited)
                assert response.status_code in [401, 429]
            else:
                # 6th request should be rate limited
                assert response.status_code == 429
                assert "rate limit" in response.json()["detail"].lower()

    async def test_registration_rate_limit(self, client: AsyncClient):
        """Test registration endpoint rate limiting."""
        # Attempt multiple registrations rapidly
        for i in range(6):
            user_data = {
                "name": fake.name(),
                "email": fake.email(),
                "password": fake.password(length=12)
            }

            response = await client.post("/api/auth/register", json=user_data)

            if i >= 5:
                # Should be rate limited after 5 attempts
                assert response.status_code == 429
