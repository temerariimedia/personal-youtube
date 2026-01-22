#!/usr/bin/env python3
"""
Setup script for PVSP (Personal Video Streaming Platform).

This script helps with initial configuration:
- Generates admin password hash
- Generates TOTP secret for MFA
- Creates .env file from template
"""

import secrets
import sys
from pathlib import Path

try:
    from passlib.context import CryptContext
    import pyotp
except ImportError:
    print("Please install dependencies first: pip install passlib[bcrypt] pyotp")
    sys.exit(1)


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def generate_password_hash(password: str) -> str:
    """Generate a bcrypt hash for the given password."""
    return pwd_context.hash(password)


def generate_totp_secret() -> str:
    """Generate a random TOTP secret."""
    return pyotp.random_base32()


def generate_jwt_secret() -> str:
    """Generate a secure random JWT secret."""
    return secrets.token_urlsafe(32)


def get_totp_uri(secret: str, username: str) -> str:
    """Get the TOTP provisioning URI for authenticator apps."""
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=username, issuer_name="PVSP")


def main():
    print("=" * 60)
    print("PVSP Setup Script")
    print("=" * 60)
    print()

    # Admin username
    username = input("Enter admin username [admin]: ").strip() or "admin"

    # Admin password
    while True:
        password = input("Enter admin password: ").strip()
        if len(password) < 8:
            print("Password must be at least 8 characters")
            continue
        confirm = input("Confirm password: ").strip()
        if password != confirm:
            print("Passwords don't match")
            continue
        break

    password_hash = generate_password_hash(password)

    # TOTP setup
    setup_mfa = input("Enable MFA (recommended)? [Y/n]: ").strip().lower()
    totp_secret = ""
    totp_uri = ""

    if setup_mfa != "n":
        totp_secret = generate_totp_secret()
        totp_uri = get_totp_uri(totp_secret, username)
        print()
        print("MFA Setup:")
        print("-" * 40)
        print(f"TOTP Secret: {totp_secret}")
        print()
        print("Scan this URI with your authenticator app:")
        print(totp_uri)
        print()

    # JWT secret
    jwt_secret = generate_jwt_secret()

    # Output
    print()
    print("=" * 60)
    print("Configuration Values")
    print("=" * 60)
    print()
    print("Add these to your backend/.env file:")
    print()
    print(f"ADMIN_USERNAME={username}")
    print(f"ADMIN_PASSWORD_HASH={password_hash}")
    if totp_secret:
        print(f"ADMIN_TOTP_SECRET={totp_secret}")
    print(f"JWT_SECRET_KEY={jwt_secret}")
    print()

    # Create .env file option
    create_env = input("Create backend/.env file? [Y/n]: ").strip().lower()
    if create_env != "n":
        backend_dir = Path(__file__).parent.parent / "backend"
        env_example = backend_dir / ".env.example"
        env_file = backend_dir / ".env"

        if env_example.exists():
            content = env_example.read_text()

            # Replace values
            content = content.replace(
                "ADMIN_USERNAME=admin",
                f"ADMIN_USERNAME={username}",
            )
            content = content.replace(
                "ADMIN_PASSWORD_HASH=",
                f"ADMIN_PASSWORD_HASH={password_hash}",
            )
            content = content.replace(
                "ADMIN_TOTP_SECRET=",
                f"ADMIN_TOTP_SECRET={totp_secret}",
            )
            content = content.replace(
                "JWT_SECRET_KEY=your-super-secret-key-change-in-production",
                f"JWT_SECRET_KEY={jwt_secret}",
            )

            env_file.write_text(content)
            print(f"Created {env_file}")
        else:
            print(f"Warning: {env_example} not found")

    print()
    print("Setup complete! Next steps:")
    print("1. Configure AWS credentials in backend/.env")
    print("2. Run: docker-compose up -d")
    print("3. Visit http://localhost:3000")


if __name__ == "__main__":
    main()
