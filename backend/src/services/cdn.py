"""CloudFront CDN service for video delivery with signed URLs."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from src.core.config import settings


class CloudFrontService:
    """Service for generating CloudFront signed URLs."""

    def __init__(self):
        self.domain = settings.cloudfront_domain
        self.key_pair_id = settings.cloudfront_key_pair_id
        self._private_key = None

    @property
    def private_key(self):
        """Lazy load the private key."""
        if self._private_key is None and settings.cloudfront_private_key_path:
            key_path = Path(settings.cloudfront_private_key_path)
            if key_path.exists():
                with open(key_path, "rb") as f:
                    self._private_key = serialization.load_pem_private_key(
                        f.read(), password=None
                    )
        return self._private_key

    def _rsa_sign(self, message: bytes) -> bytes:
        """Sign a message using RSA-SHA1."""
        if not self.private_key:
            raise ValueError("CloudFront private key not configured")

        return self.private_key.sign(message, padding.PKCS1v15(), hashes.SHA1())

    def _make_policy(self, url: str, expires: datetime) -> str:
        """Create a CloudFront policy."""
        import json

        policy = {
            "Statement": [
                {
                    "Resource": url,
                    "Condition": {
                        "DateLessThan": {
                            "AWS:EpochTime": int(expires.timestamp())
                        }
                    },
                }
            ]
        }
        return json.dumps(policy, separators=(",", ":"))

    def _url_safe_base64(self, data: bytes) -> str:
        """Encode bytes to URL-safe base64."""
        import base64

        return (
            base64.b64encode(data)
            .decode("utf-8")
            .replace("+", "-")
            .replace("=", "_")
            .replace("/", "~")
        )

    def generate_signed_url(
        self,
        key: str,
        expires_in: int = 3600,
    ) -> str:
        """Generate a signed URL for a CloudFront resource.

        Args:
            key: The S3 key (path) of the resource
            expires_in: Expiration time in seconds (default 1 hour)

        Returns:
            Signed CloudFront URL
        """
        if not self.domain:
            # Fallback to direct S3 URL if CloudFront not configured
            from src.services.s3 import s3_service

            return s3_service.generate_presigned_url(key, expires_in=expires_in)

        url = f"https://{self.domain}/{key}"
        expires = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        # Create and sign the policy
        policy = self._make_policy(url, expires)
        signature = self._rsa_sign(policy.encode("utf-8"))

        # Build the signed URL
        signed_url = (
            f"{url}"
            f"?Policy={self._url_safe_base64(policy.encode('utf-8'))}"
            f"&Signature={self._url_safe_base64(signature)}"
            f"&Key-Pair-Id={self.key_pair_id}"
        )

        return signed_url

    def generate_manifest_url(self, video_id: str, expires_in: int = 7200) -> str:
        """Generate a signed URL for an HLS manifest.

        Args:
            video_id: The video ID
            expires_in: Expiration time in seconds (default 2 hours)

        Returns:
            Signed URL for the master manifest
        """
        key = f"videos/{video_id}/manifest.m3u8"
        return self.generate_signed_url(key, expires_in)

    def generate_thumbnail_url(self, video_id: str, expires_in: int = 86400) -> str:
        """Generate a signed URL for a thumbnail.

        Args:
            video_id: The video ID
            expires_in: Expiration time in seconds (default 24 hours)

        Returns:
            Signed URL for the thumbnail
        """
        key = f"videos/{video_id}/thumbnail.jpg"
        return self.generate_signed_url(key, expires_in)

    def get_base_url(self) -> str:
        """Get the base CDN URL."""
        if self.domain:
            return f"https://{self.domain}"
        return ""


# Singleton instance
cdn_service = CloudFrontService()
