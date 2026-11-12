"""Multi-CDN service for intelligent CDN routing and failover."""

import time
from enum import Enum
from typing import Any

import httpx


class CDNProvider(str, Enum):
    """CDN provider types."""

    CLOUDFRONT = "cloudfront"
    FASTLY = "fastly"
    AKAMAI = "akamai"


class CDNService:
    """Manages multiple CDN providers with intelligent routing."""

    def __init__(self):
        """Initialize multi-CDN service."""
        self.providers: dict[CDNProvider, dict[str, Any]] = {}
        self.performance_metrics: dict[CDNProvider, list[float]] = {}
        self.failover_enabled = True

    def register_provider(
        self,
        provider: CDNProvider,
        domain: str,
        config: dict[str, Any] | None = None,
    ) -> None:
        """Register a CDN provider.

        Args:
            provider: CDN provider type
            domain: CDN domain
            config: Provider-specific configuration
        """
        self.providers[provider] = {
            "domain": domain,
            "config": config or {},
            "enabled": True,
            "last_check": 0,
            "health_status": "unknown",
        }
        self.performance_metrics[provider] = []

    def get_url(
        self,
        key: str,
        provider: CDNProvider | None = None,
        expires_in: int = 3600,
    ) -> str:
        """Get CDN URL for a resource.

        Args:
            key: S3 key or resource path
            provider: Specific provider to use (None = auto-select)
            expires_in: URL expiration in seconds

        Returns:
            CDN URL
        """
        if provider is None:
            provider = self.select_best_provider()

        if provider not in self.providers:
            raise ValueError(f"Provider {provider} not registered")

        provider_config = self.providers[provider]
        domain = provider_config["domain"]

        # Generate signed URL based on provider
        if provider == CDNProvider.CLOUDFRONT:
            return self._generate_cloudfront_url(key, domain, expires_in, provider_config)
        elif provider == CDNProvider.FASTLY:
            return self._generate_fastly_url(key, domain, expires_in, provider_config)
        elif provider == CDNProvider.AKAMAI:
            return self._generate_akamai_url(key, domain, expires_in, provider_config)
        else:
            # Fallback to simple URL
            return f"https://{domain}/{key}"

    def select_best_provider(self, region: str | None = None) -> CDNProvider:
        """Select best CDN provider based on performance metrics.

        Args:
            region: User region (for geographic routing)

        Returns:
            Best CDN provider
        """
        # Check provider health
        available_providers = [
            p for p, config in self.providers.items()
            if config["enabled"] and config["health_status"] == "healthy"
        ]

        if not available_providers:
            # Fallback to any enabled provider
            available_providers = [p for p, config in self.providers.items() if config["enabled"]]

        if not available_providers:
            # Last resort: use first registered provider
            available_providers = list(self.providers.keys())

        # Select based on performance metrics
        best_provider = available_providers[0]
        best_avg_latency = float("inf")

        for provider in available_providers:
            metrics = self.performance_metrics.get(provider, [])
            if metrics:
                avg_latency = sum(metrics[-10:]) / len(metrics[-10:])  # Last 10 measurements
                if avg_latency < best_avg_latency:
                    best_avg_latency = avg_latency
                    best_provider = provider

        return best_provider

    async def check_provider_health(self, provider: CDNProvider) -> bool:
        """Check health of a CDN provider.

        Args:
            provider: CDN provider to check

        Returns:
            True if healthy, False otherwise
        """
        if provider not in self.providers:
            return False

        config = self.providers[provider]
        domain = config["domain"]

        try:
            # Test with a small health check request
            test_url = f"https://{domain}/health"
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(test_url)
                is_healthy = response.status_code < 500

                # Measure latency
                latency = response.elapsed.total_seconds()
                self.performance_metrics[provider].append(latency)

                # Keep only last 100 measurements
                if len(self.performance_metrics[provider]) > 100:
                    self.performance_metrics[provider] = self.performance_metrics[provider][-100:]

                config["health_status"] = "healthy" if is_healthy else "unhealthy"
                config["last_check"] = time.time()

                return is_healthy
        except Exception:
            config["health_status"] = "unhealthy"
            config["last_check"] = time.time()
            return False

    async def check_all_providers(self) -> None:
        """Check health of all registered providers."""
        for provider in self.providers.keys():
            await self.check_provider_health(provider)

    def _generate_cloudfront_url(
        self,
        key: str,
        domain: str,
        expires_in: int,
        config: dict[str, Any],
    ) -> str:
        """Generate CloudFront signed URL."""
        from src.services.cdn import cdn_service

        # Use existing CloudFront service
        return cdn_service.generate_signed_url(key, expires_in)

    def _generate_fastly_url(
        self,
        key: str,
        domain: str,
        expires_in: int,
        config: dict[str, Any],
    ) -> str:
        """Generate Fastly URL (simplified - in production, use Fastly API)."""
        # Fastly uses token-based authentication
        token = config.get("token", "")
        if token:
            return f"https://{domain}/{key}?token={token}&expires={int(time.time()) + expires_in}"
        return f"https://{domain}/{key}"

    def _generate_akamai_url(
        self,
        key: str,
        domain: str,
        expires_in: int,
        config: dict[str, Any],
    ) -> str:
        """Generate Akamai URL (simplified - in production, use Akamai API)."""
        # Akamai uses edge token authentication
        return f"https://{domain}/{key}"

    def get_failover_urls(self, key: str, expires_in: int = 3600) -> list[str]:
        """Get URLs from all available CDNs for failover.

        Args:
            key: Resource key
            expires_in: URL expiration

        Returns:
            List of CDN URLs ordered by preference
        """
        urls = []
        provider = self.select_best_provider()

        # Primary URL
        urls.append(self.get_url(key, provider, expires_in))

        # Fallback URLs from other providers
        for p in self.providers.keys():
            if p != provider and self.providers[p]["enabled"]:
                try:
                    url = self.get_url(key, p, expires_in)
                    urls.append(url)
                except Exception:
                    # Skip if URL generation fails
                    pass

        return urls


# Singleton instance
multi_cdn = CDNService()
