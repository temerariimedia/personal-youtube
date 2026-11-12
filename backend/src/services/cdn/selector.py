"""CDN selector service for intelligent CDN routing based on performance and geography."""

import time
from typing import Any

import httpx

from src.services.cdn.multi_cdn import CDNProvider, multi_cdn

# GeoIP lookup (optional - install python-geoip2 or use alternative)
try:
    import geoip2.database
    GEOIP_AVAILABLE = True
except ImportError:
    GEOIP_AVAILABLE = False


class CDNSelector:
    """Selects optimal CDN based on client location and performance."""

    def __init__(self):
        """Initialize CDN selector."""
        self.geo_reader = None
        if GEOIP_AVAILABLE:
            try:
                # In production, use MaxMind GeoIP2 database
                # self.geo_reader = geoip2.database.Reader('/path/to/GeoLite2-City.mmdb')
                pass
            except Exception:
                pass
        self.region_routing: dict[str, CDNProvider] = {
            # Geographic routing rules
            "us-east": CDNProvider.CLOUDFRONT,
            "us-west": CDNProvider.FASTLY,
            "eu": CDNProvider.AKAMAI,
            "asia": CDNProvider.AKAMAI,
            "default": CDNProvider.CLOUDFRONT,
        }

    def select_cdn_by_region(self, ip_address: str | None = None) -> CDNProvider:
        """Select CDN based on client geographic region.

        Args:
            ip_address: Client IP address (None = use default)

        Returns:
            Recommended CDN provider
        """
        if not ip_address or not self.geo_reader:
            return self.region_routing["default"]

        try:
            match = self.geo_reader.get(ip_address)
            if match and "continent" in match:
                continent = match["continent"]["code"]

                if continent in ["NA"]:
                    # North America - prefer CloudFront or Fastly
                    return CDNProvider.CLOUDFRONT
                elif continent in ["EU"]:
                    # Europe - prefer Akamai or Fastly
                    return CDNProvider.AKAMAI
                elif continent in ["AS"]:
                    # Asia - prefer Akamai
                    return CDNProvider.AKAMAI
                else:
                    return self.region_routing["default"]
        except Exception:
            # Fallback on error
            return self.region_routing["default"]

        return self.region_routing["default"]

    async def test_cdn_performance(
        self,
        test_urls: dict[CDNProvider, str],
        timeout: float = 5.0,
    ) -> dict[CDNProvider, dict[str, Any]]:
        """Test CDN performance by measuring latency.

        Args:
            test_urls: Dictionary mapping providers to test URLs
            timeout: Request timeout in seconds

        Returns:
            Performance metrics for each CDN
        """
        results = {}

        async with httpx.AsyncClient(timeout=timeout) as client:
            tasks = []
            for provider, url in test_urls.items():
                tasks.append(self._measure_latency(client, provider, url))

            provider_results = await asyncio.gather(*tasks, return_exceptions=True)

            for provider, result in zip(test_urls.keys(), provider_results):
                if isinstance(result, Exception):
                    results[provider] = {
                        "latency": float("inf"),
                        "status": "error",
                        "error": str(result),
                    }
                else:
                    results[provider] = result

        return results

    async def _measure_latency(
        self,
        client: httpx.AsyncClient,
        provider: CDNProvider,
        url: str,
    ) -> dict[str, Any]:
        """Measure latency for a single CDN.

        Args:
            client: HTTP client
            provider: CDN provider
            url: Test URL

        Returns:
            Performance metrics
        """
        start_time = time.time()
        try:
            response = await client.get(url)
            latency = time.time() - start_time

            return {
                "latency": latency,
                "status": "success" if response.status_code < 400 else "error",
                "status_code": response.status_code,
            }
        except Exception as e:
            latency = time.time() - start_time
            return {
                "latency": latency,
                "status": "error",
                "error": str(e),
            }

    def select_best_cdn(
        self,
        performance_results: dict[CDNProvider, dict[str, Any]],
        ip_address: str | None = None,
    ) -> CDNProvider:
        """Select best CDN based on performance and geography.

        Args:
            performance_results: Performance test results
            ip_address: Client IP address

        Returns:
            Best CDN provider
        """
        # Filter to only successful results
        successful = {
            p: r for p, r in performance_results.items()
            if r.get("status") == "success"
        }

        if not successful:
            # Fallback to geographic routing
            return self.select_cdn_by_region(ip_address)

        # Select fastest CDN
        best_provider = min(successful.keys(), key=lambda p: successful[p]["latency"])

        # Consider geographic preference if performance is similar
        geo_provider = self.select_cdn_by_region(ip_address)
        if geo_provider in successful:
            geo_latency = successful[geo_provider]["latency"]
            best_latency = successful[best_provider]["latency"]

            # If geographic CDN is within 20% of best, prefer it
            if geo_latency <= best_latency * 1.2:
                return geo_provider

        return best_provider

    def get_cdn_recommendations(
        self,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        """Get CDN recommendations for a client.

        Args:
            ip_address: Client IP address

        Returns:
            CDN recommendations with primary and fallback URLs
        """
        # Select primary CDN
        primary_cdn = self.select_cdn_by_region(ip_address)

        # Get fallback CDNs
        fallback_cdns = [
            p for p in CDNProvider
            if p != primary_cdn and multi_cdn.providers.get(p, {}).get("enabled", False)
        ]

        return {
            "primary": primary_cdn.value,
            "fallbacks": [p.value for p in fallback_cdns],
            "region": self._get_region_from_ip(ip_address),
        }

    def _get_region_from_ip(self, ip_address: str | None) -> str:
        """Get region code from IP address.

        Args:
            ip_address: Client IP

        Returns:
            Region code
        """
        if not ip_address or not self.geo_reader:
            return "unknown"

        try:
            match = self.geo_reader.get(ip_address)
            if match and "continent" in match:
                return match["continent"]["code"]
        except Exception:
            pass

        return "unknown"


# Import asyncio for gather
import asyncio

# Singleton instance
cdn_selector = CDNSelector()
