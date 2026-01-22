"""Integration tests for authentication flow."""

import pyotp
import pytest
from fastapi import status

from src.core.security import get_password_hash


class TestAuthFlow:
    """Integration tests for complete authentication flow."""

    def test_login_without_mfa(self, client, test_settings):
        """Test login flow without MFA configured."""
        # Set password hash for test user
        test_password = "test_password"
        password_hash = get_password_hash(test_password)
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_password_hash", password_hash)
            m.setattr(test_settings, "admin_totp_secret", "")  # No MFA
            
            response = client.post(
                "/auth/login",
                json={
                    "username": test_settings.admin_username,
                    "password": test_password,
                },
            )
            
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert data["requires_mfa"] is False
            assert data["mfa_token"] is None

    def test_login_with_mfa_required(self, client, test_settings):
        """Test login flow with MFA configured."""
        test_password = "test_password"
        password_hash = get_password_hash(test_password)
        totp_secret = pyotp.random_base32()
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_password_hash", password_hash)
            m.setattr(test_settings, "admin_totp_secret", totp_secret)
            
            response = client.post(
                "/auth/login",
                json={
                    "username": test_settings.admin_username,
                    "password": test_password,
                },
            )
            
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert data["requires_mfa"] is True
            assert data["mfa_token"] is not None
            assert len(data["mfa_token"]) > 0

    def test_login_invalid_credentials(self, client, test_settings):
        """Test login with invalid credentials."""
        test_password = "test_password"
        password_hash = get_password_hash(test_password)
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_password_hash", password_hash)
            
            # Wrong password
            response = client.post(
                "/auth/login",
                json={
                    "username": test_settings.admin_username,
                    "password": "wrong_password",
                },
            )
            
            assert response.status_code == status.HTTP_401_UNAUTHORIZED
            
            # Wrong username
            response = client.post(
                "/auth/login",
                json={
                    "username": "wrong_username",
                    "password": test_password,
                },
            )
            
            assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_mfa_verification_success(self, client, test_settings):
        """Test successful MFA verification."""
        test_password = "test_password"
        password_hash = get_password_hash(test_password)
        totp_secret = pyotp.random_base32()
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_password_hash", password_hash)
            m.setattr(test_settings, "admin_totp_secret", totp_secret)
            
            # Step 1: Login to get MFA token
            login_response = client.post(
                "/auth/login",
                json={
                    "username": test_settings.admin_username,
                    "password": test_password,
                },
            )
            
            assert login_response.status_code == status.HTTP_200_OK
            login_data = login_response.json()
            assert login_data["requires_mfa"] is True
            mfa_token = login_data["mfa_token"]
            
            # Step 2: Generate valid TOTP code
            totp = pyotp.TOTP(totp_secret)
            code = totp.now()
            
            # Step 3: Verify MFA
            verify_response = client.post(
                "/auth/verify-mfa",
                json={
                    "mfa_token": mfa_token,
                    "code": code,
                },
            )
            
            assert verify_response.status_code == status.HTTP_200_OK
            token_data = verify_response.json()
            assert "access_token" in token_data
            assert "refresh_token" in token_data
            assert token_data["token_type"] == "bearer"
            assert len(token_data["access_token"]) > 0
            assert len(token_data["refresh_token"]) > 0

    def test_mfa_verification_invalid_code(self, client, test_settings):
        """Test MFA verification with invalid code."""
        test_password = "test_password"
        password_hash = get_password_hash(test_password)
        totp_secret = pyotp.random_base32()
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_password_hash", password_hash)
            m.setattr(test_settings, "admin_totp_secret", totp_secret)
            
            # Login to get MFA token
            login_response = client.post(
                "/auth/login",
                json={
                    "username": test_settings.admin_username,
                    "password": test_password,
                },
            )
            
            mfa_token = login_response.json()["mfa_token"]
            
            # Try to verify with wrong code
            verify_response = client.post(
                "/auth/verify-mfa",
                json={
                    "mfa_token": mfa_token,
                    "code": "000000",  # Invalid code
                },
            )
            
            assert verify_response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_mfa_verification_invalid_token(self, client, test_settings):
        """Test MFA verification with invalid MFA token."""
        totp_secret = pyotp.random_base32()
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_totp_secret", totp_secret)
            
            # Try to verify with invalid MFA token
            verify_response = client.post(
                "/auth/verify-mfa",
                json={
                    "mfa_token": "invalid-mfa-token",
                    "code": "123456",
                },
            )
            
            assert verify_response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_token_refresh_success(self, client, test_settings):
        """Test successful token refresh."""
        test_password = "test_password"
        password_hash = get_password_hash(test_password)
        totp_secret = pyotp.random_base32()
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_password_hash", password_hash)
            m.setattr(test_settings, "admin_totp_secret", totp_secret)
            
            # Login and get tokens
            login_response = client.post(
                "/auth/login",
                json={
                    "username": test_settings.admin_username,
                    "password": test_password,
                },
            )
            
            mfa_token = login_response.json()["mfa_token"]
            totp = pyotp.TOTP(totp_secret)
            code = totp.now()
            
            verify_response = client.post(
                "/auth/verify-mfa",
                json={
                    "mfa_token": mfa_token,
                    "code": code,
                },
            )
            
            refresh_token = verify_response.json()["refresh_token"]
            
            # Refresh the access token
            refresh_response = client.post(
                "/auth/refresh",
                json={
                    "refresh_token": refresh_token,
                },
            )
            
            assert refresh_response.status_code == status.HTTP_200_OK
            new_tokens = refresh_response.json()
            assert "access_token" in new_tokens
            assert "refresh_token" in new_tokens
            # New tokens should be different
            assert new_tokens["access_token"] != verify_response.json()["access_token"]
            assert new_tokens["refresh_token"] != refresh_token

    def test_token_refresh_invalid_token(self, client):
        """Test token refresh with invalid refresh token."""
        response = client.post(
            "/auth/refresh",
            json={
                "refresh_token": "invalid-refresh-token",
            },
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_logout(self, client):
        """Test logout endpoint."""
        response = client.post("/auth/logout")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["success"] is True

    def test_protected_endpoint_without_token(self, client):
        """Test that protected endpoints require authentication."""
        # Try to access a protected endpoint without token
        # Assuming /upload/initiate requires auth
        response = client.post(
            "/upload/initiate",
            json={
                "filename": "test.mp4",
                "file_size": 1000,
                "content_type": "video/mp4",
            },
        )
        
        # Should return 401 or 403
        assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]

    def test_protected_endpoint_with_valid_token(self, client, test_settings):
        """Test that protected endpoints work with valid token."""
        test_password = "test_password"
        password_hash = get_password_hash(test_password)
        totp_secret = pyotp.random_base32()
        
        with pytest.MonkeyPatch().context() as m:
            m.setattr(test_settings, "admin_password_hash", password_hash)
            m.setattr(test_settings, "admin_totp_secret", totp_secret)
            
            # Get access token
            login_response = client.post(
                "/auth/login",
                json={
                    "username": test_settings.admin_username,
                    "password": test_password,
                },
            )
            
            mfa_token = login_response.json()["mfa_token"]
            totp = pyotp.TOTP(totp_secret)
            code = totp.now()
            
            verify_response = client.post(
                "/auth/verify-mfa",
                json={
                    "mfa_token": mfa_token,
                    "code": code,
                },
            )
            
            access_token = verify_response.json()["access_token"]
            
            # Use token to access protected endpoint
            response = client.post(
                "/upload/initiate",
                json={
                    "filename": "test.mp4",
                    "file_size": 1000,
                    "content_type": "video/mp4",
                },
                headers={
                    "Authorization": f"Bearer {access_token}",
                },
            )
            
            # Should succeed (or return validation error, not auth error)
            assert response.status_code != status.HTTP_401_UNAUTHORIZED
            assert response.status_code != status.HTTP_403_FORBIDDEN
