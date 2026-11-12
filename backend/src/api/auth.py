"""Authentication API endpoints."""

from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_admin_from_cookie
from src.core.config import settings
from src.core.database import get_db
from src.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    generate_totp_secret,
    get_totp_uri,
    verify_password,
    verify_totp,
)
from src.schemas.auth import (
    LoginRequest,
    LoginResponse,
    MFASetupResponse,
    MFAVerifyRequest,
    RefreshRequest,
    TokenResponse,
)

router = APIRouter()

# Store pending MFA verifications (in production, use Redis with TTL)
pending_mfa: dict[str, dict] = {}


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    """Set HttpOnly cookies for authentication tokens."""
    # Determine if we're in production
    is_production = settings.environment == "production"
    
    # Access token cookie (shorter expiration)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=is_production,  # Only use Secure in production (HTTPS)
        samesite="lax",
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path="/",
    )
    
    # Refresh token cookie (longer expiration)
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=is_production,
        samesite="lax",
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    """Clear authentication cookies."""
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")


@router.post("/login", response_model=LoginResponse)
async def login(data: LoginRequest, response: Response) -> LoginResponse:
    """Login with username and password."""
    # Verify credentials
    if data.username != settings.admin_username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not settings.admin_password_hash:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Admin password not configured",
        )

    if not verify_password(data.password, settings.admin_password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    # Check if MFA is configured
    if settings.admin_totp_secret:
        # Generate MFA token
        mfa_token = str(uuid4())
        pending_mfa[mfa_token] = {
            "username": data.username,
            "expires": datetime.now(timezone.utc) + timedelta(minutes=5),
        }

        return LoginResponse(requires_mfa=True, mfa_token=mfa_token)
    else:
        # No MFA, set cookies directly
        access_token = create_access_token({"sub": data.username})
        refresh_token = create_refresh_token({"sub": data.username})
        set_auth_cookies(response, access_token, refresh_token)

        return LoginResponse(
            requires_mfa=False,
            mfa_token=None,
        )


@router.post("/verify-mfa", response_model=TokenResponse)
async def verify_mfa(data: MFAVerifyRequest, response: Response) -> TokenResponse:
    """Verify MFA code and set authentication cookies."""
    # Check pending MFA
    if data.mfa_token not in pending_mfa:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired MFA token",
        )

    mfa_info = pending_mfa[data.mfa_token]

    # Check expiration
    if datetime.now(timezone.utc) > mfa_info["expires"]:
        del pending_mfa[data.mfa_token]
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="MFA token expired",
        )

    # Verify TOTP code
    if not verify_totp(settings.admin_totp_secret, data.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid MFA code",
        )

    # Clean up pending MFA
    del pending_mfa[data.mfa_token]

    # Generate tokens
    access_token = create_access_token({"sub": mfa_info["username"]})
    refresh_token = create_refresh_token({"sub": mfa_info["username"]})

    # Set HttpOnly cookies
    set_auth_cookies(response, access_token, refresh_token)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer"
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    request: Request,
    response: Response,
    data: RefreshRequest | None = None,
) -> TokenResponse:
    """Refresh access token using refresh token from cookie or request body."""
    # Try to get refresh token from cookie first, then from request body
    refresh_token_value = None
    if "refresh_token" in request.cookies:
        refresh_token_value = request.cookies["refresh_token"]
    elif data and data.refresh_token:
        refresh_token_value = data.refresh_token
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token required",
        )

    payload = decode_token(refresh_token_value)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    username = payload.get("sub")
    if username != settings.admin_username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    # Generate new tokens
    access_token = create_access_token({"sub": username})
    new_refresh_token = create_refresh_token({"sub": username})

    # Set HttpOnly cookies
    set_auth_cookies(response, access_token, new_refresh_token)

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer"
    )


@router.post("/logout")
async def logout(response: Response) -> dict:
    """Logout and clear authentication cookies."""
    clear_auth_cookies(response)
    return {"success": True}


@router.get("/me")
async def get_current_user(
    admin: Annotated[str, Depends(get_current_admin_from_cookie)],
) -> dict:
    """Get current authenticated user information."""
    return {
        "username": admin,
        "authenticated": True,
    }


@router.get("/mfa/setup", response_model=MFASetupResponse)
async def setup_mfa() -> MFASetupResponse:
    """Generate MFA setup info (for initial configuration)."""
    # Generate new TOTP secret
    secret = generate_totp_secret()
    uri = get_totp_uri(secret, settings.admin_username)

    return MFASetupResponse(
        secret=secret,
        qr_code_uri=uri,
    )
