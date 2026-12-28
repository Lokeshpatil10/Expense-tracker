from unittest.mock import patch

import pytest

from app import models
from tests import conftest


@pytest.fixture(autouse=True)
def setup_database():
    models.Base.metadata.drop_all(bind=conftest.engine)
    models.Base.metadata.create_all(bind=conftest.engine)
    yield


class TestRegistration:
    def test_register_user_success(self, client):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "Test User",
                "email": "test@example.com",
                "password": "securepassword123",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_register_duplicate_email(self, client):
        client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "First User",
                "email": "duplicate@example.com",
                "password": "password123",
            },
        )
        response = client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "Second User",
                "email": "duplicate@example.com",
                "password": "password456",
            },
        )
        assert response.status_code == 409


class TestLogin:
    def test_login_success(self, client):
        client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "Login User",
                "email": "login@example.com",
                "password": "password123",
            },
        )
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "login@example.com", "password": "password123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

    def test_login_invalid_password(self, client):
        client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "Invalid Pass User",
                "email": "invalidpass@example.com",
                "password": "correctpassword",
            },
        )
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "invalidpass@example.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401

    def test_login_nonexistent_email(self, client):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@example.com", "password": "password123"},
        )
        assert response.status_code == 401


class TestGetCurrentUser:
    def test_get_current_user_authenticated(self, client):
        reg_response = client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "Profile User",
                "email": "profile@example.com",
                "password": "password123",
            },
        )
        token = reg_response.json()["access_token"]

        response = client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "profile@example.com"
        assert data["display_name"] == "Profile User"

    def test_get_current_user_unauthenticated(self, client):
        response = client.get("/api/v1/users/me")
        assert response.status_code == 401

    def test_get_current_user_invalid_token(self, client):
        response = client.get(
            "/api/v1/users/me", headers={"Authorization": "Bearer invalid-token"}
        )
        assert response.status_code == 401


class TestGoogleOAuth:
    @patch("app.integrations.google_oauth.verify_google_id_token")
    def test_google_oauth_registration_success(self, mock_verify, client):
        """Google OAuth user can register without providing a password."""
        mock_verify.return_value = {
            "sub": "google_sub_123",
            "email": "googleuser@example.com",
            "name": "Google User",
            "email_verified": True,
        }
        response = client.post(
            "/api/v1/auth/google", json={"id_token": "fake_google_id_token"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    @patch("app.integrations.google_oauth.verify_google_id_token")
    def test_google_oauth_login_existing_user(self, mock_verify, client):
        """Existing Google OAuth user can log in without a password."""
        mock_verify.return_value = {
            "sub": "google_sub_123",
            "email": "googleuser@example.com",
            "name": "Google User",
            "email_verified": True,
        }
        client.post("/api/v1/auth/google", json={"id_token": "fake_google_id_token"})
        response = client.post(
            "/api/v1/auth/google", json={"id_token": "fake_google_id_token"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

    @patch("app.integrations.google_oauth.verify_google_id_token")
    def test_google_oauth_invalid_token(self, mock_verify, client):
        """Invalid Google ID token returns 401."""
        mock_verify.return_value = None
        response = client.post(
            "/api/v1/auth/google", json={"id_token": "invalid_token"}
        )
        assert response.status_code == 401
        assert "Invalid Google ID token" in response.json()["error"]["message"]

    @patch("app.integrations.google_oauth.verify_google_id_token")
    def test_google_oauth_links_to_existing_email_account(self, mock_verify, client):
        """Google OAuth links to an existing email/password user account."""
        mock_verify.return_value = {
            "sub": "google_sub_456",
            "email": "existing@example.com",
            "name": "Existing User",
            "email_verified": True,
        }
        client.post(
            "/api/v1/auth/register",
            json={
                "display_name": "Existing User",
                "email": "existing@example.com",
                "password": "password123",
            },
        )
        response = client.post(
            "/api/v1/auth/google", json={"id_token": "fake_google_id_token"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
