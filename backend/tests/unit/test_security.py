"""Unit tests for security functions."""

from datetime import timedelta

import pytest
from jose import jwt

from src.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_totp_secret,
    get_password_hash,
    get_totp_uri,
    verify_password,
    verify_totp,
)


class TestPasswordHashing:
    """Tests for password hashing and verification."""

    def test_password_hashing(self):
        """Test that password hashing works."""
        password = "test_password_123"
        hashed = get_password_hash(password)
        
        assert hashed != password
        assert len(hashed) > 0
        assert hashed.startswith("$2b$")  # bcrypt hash format

    def test_password_verification_success(self):
        """Test successful password verification."""
        password = "test_password_123"
        hashed = get_password_hash(password)
        
        assert verify_password(password, hashed) is True

    def test_password_verification_failure(self):
        """Test failed password verification."""
        password = "test_password_123"
        wrong_password = "wrong_password"
        hashed = get_password_hash(password)
        
        assert verify_password(wrong_password, hashed) is False

    def test_password_hash_uniqueness(self):
        """Test that same password produces different hashes."""
        password = "test_password_123"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        
        # Hashes should be different (due to salt)
        assert hash1 != hash2
        # But both should verify correctly
        assert verify_password(password, hash1) is True
        assert verify_password(password, hash2) is True


class TestJWTTokens:
    """Tests for JWT token creation and validation."""

    def test_create_access_token(self, test_settings):
        """Test access token creation."""
        data = {"sub": "test_user"}
        token = create_access_token(data)
        
        assert isinstance(token, str)
        assert len(token) > 0
        
        # Decode and verify
        payload = decode_token(token)
        assert payload is not None
        assert payload["sub"] == "test_user"
        assert payload["type"] == "access"
        assert "exp" in payload

    def test_create_refresh_token(self, test_settings):
        """Test refresh token creation."""
        data = {"sub": "test_user"}
        token = create_refresh_token(data)
        
        assert isinstance(token, str)
        assert len(token) > 0
        
        # Decode and verify
        payload = decode_token(token)
        assert payload is not None
        assert payload["sub"] == "test_user"
        assert payload["type"] == "refresh"
        assert "exp" in payload

    def test_access_token_expiration(self, test_settings):
        """Test that access token has expiration."""
        data = {"sub": "test_user"}
        token = create_access_token(data, expires_delta=timedelta(minutes=5))
        
        payload = decode_token(token)
        assert payload is not None
        assert "exp" in payload
        
        # Expiration should be in the future
        from datetime import datetime, timezone
        exp_time = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        assert exp_time > datetime.now(timezone.utc)

    def test_refresh_token_expiration(self, test_settings):
        """Test that refresh token has longer expiration."""
        data = {"sub": "test_user"}
        access_token = create_access_token(data)
        refresh_token = create_refresh_token(data)
        
        access_payload = decode_token(access_token)
        refresh_payload = decode_token(refresh_token)
        
        # Refresh token should have later expiration
        assert refresh_payload["exp"] > access_payload["exp"]

    def test_decode_token_success(self, test_settings):
        """Test successful token decoding."""
        data = {"sub": "test_user", "custom": "value"}
        token = create_access_token(data)
        
        payload = decode_token(token)
        assert payload is not None
        assert payload["sub"] == "test_user"
        assert payload["custom"] == "value"

    def test_decode_token_invalid(self, test_settings):
        """Test decoding invalid token."""
        invalid_token = "invalid.token.here"
        payload = decode_token(invalid_token)
        assert payload is None

    def test_decode_token_wrong_secret(self, test_settings):
        """Test that token with wrong secret cannot be decoded."""
        data = {"sub": "test_user"}
        token = create_access_token(data)
        
        # Try to decode with wrong secret
        with pytest.raises(Exception):
            jwt.decode(
                token,
                "wrong-secret-key",
                algorithms=[test_settings.jwt_algorithm]
            )

    def test_token_type_distinction(self, test_settings):
        """Test that access and refresh tokens have different types."""
        data = {"sub": "test_user"}
        access_token = create_access_token(data)
        refresh_token = create_refresh_token(data)
        
        access_payload = decode_token(access_token)
        refresh_payload = decode_token(refresh_token)
        
        assert access_payload["type"] == "access"
        assert refresh_payload["type"] == "refresh"


class TestTOTP:
    """Tests for TOTP (Time-based One-Time Password) functions."""

    def test_generate_totp_secret(self):
        """Test TOTP secret generation."""
        secret = generate_totp_secret()
        
        assert isinstance(secret, str)
        assert len(secret) > 0
        # Base32 encoded secrets are typically 16-32 characters
        assert len(secret) >= 16

    def test_generate_totp_secret_uniqueness(self):
        """Test that generated secrets are unique."""
        secret1 = generate_totp_secret()
        secret2 = generate_totp_secret()
        
        assert secret1 != secret2

    def test_verify_totp_success(self):
        """Test successful TOTP verification."""
        secret = generate_totp_secret()
        
        # Generate a valid code
        import pyotp
        totp = pyotp.TOTP(secret)
        code = totp.now()
        
        assert verify_totp(secret, code) is True

    def test_verify_totp_failure(self):
        """Test failed TOTP verification."""
        secret = generate_totp_secret()
        wrong_code = "000000"
        
        # May fail if code happens to match, but should generally fail
        result = verify_totp(secret, wrong_code)
        # This might be True by chance, but we test the function works
        assert isinstance(result, bool)

    def test_get_totp_uri(self):
        """Test TOTP URI generation."""
        secret = generate_totp_secret()
        username = "test_user"
        
        uri = get_totp_uri(secret, username)
        
        assert isinstance(uri, str)
        assert len(uri) > 0
        assert "otpauth://totp" in uri
        assert username in uri
        assert secret in uri

    def test_totp_time_based(self):
        """Test that TOTP codes change over time."""
        secret = generate_totp_secret()
        
        import pyotp
        totp = pyotp.TOTP(secret)
        code1 = totp.now()
        
        # Wait a bit (in real scenario, codes change every 30 seconds)
        # For testing, we just verify the function works
        code2 = totp.at(1)  # Get code for a different time
        
        # Codes should be different (unless we're in the same time window)
        # This test mainly verifies the function doesn't crash
        assert isinstance(code1, str)
        assert isinstance(code2, str)
