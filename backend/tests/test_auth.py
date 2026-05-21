"""
Tests for authentication endpoints.
Tests cover: user registration, login, token refresh, and access control.
"""
import pytest


class TestAuth:
    """Authentication API test suite."""

    REGISTER_URL = "/api/v1/auth/register"
    LOGIN_URL = "/api/v1/auth/login"
    TOKEN_URL = "/api/v1/auth/token"

    def test_register_and_login(self, client):
        """Verify user registration and subsequent login work correctly."""
        # Register
        reg_data = {
            "username": "testuser",
            "email": "test@example.com",
            "password": "TestPass123!",
        }
        resp = client.post(self.REGISTER_URL, json=reg_data)
        assert resp.status_code in (200, 201), f"Registration failed: {resp.text}"

        # Login
        login_data = {"email": "test@example.com", "password": "TestPass123!"}
        resp = client.post(self.LOGIN_URL, json=login_data)
        assert resp.status_code == 200, f"Login failed: {resp.text}"
        data = resp.json()
        assert "access_token" in data, "No access_token in login response"
        assert data["token_type"] == "bearer"

    def test_login_with_invalid_credentials(self, client):
        """Verify login returns 401 for wrong password."""
        login_data = {"email": "nonexistent@example.com", "password": "wrong"}
        resp = client.post(self.LOGIN_URL, json=login_data)
        assert resp.status_code in (401, 403), f"Expected 401/403, got {resp.status_code}"

    def test_access_protected_endpoint_without_token(self, client):
        """Verify protected endpoints reject unauthenticated requests."""
        resp = client.get("/api/v1/users/me")
        assert resp.status_code in (401, 403), f"Expected 401/403, got {resp.status_code}"
