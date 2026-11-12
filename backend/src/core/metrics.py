"""Prometheus metrics for PVSP."""

from prometheus_client import Counter, Gauge, Histogram, generate_latest, REGISTRY

# HTTP request metrics
requests_total = Counter(
    "pvsp_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status"],
)

request_duration_seconds = Histogram(
    "pvsp_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Upload metrics
uploads_total = Counter(
    "pvsp_uploads_total",
    "Total number of video uploads",
    ["status"],
)

# Transcoding metrics
transcodes_total = Counter(
    "pvsp_transcodes_total",
    "Total number of video transcodes",
    ["quality", "status"],
)

transcode_duration_seconds = Histogram(
    "pvsp_transcode_duration_seconds",
    "Video transcoding duration in seconds",
    ["quality"],
    buckets=(10, 30, 60, 120, 300, 600, 1200, 1800, 3600),
)

# Circuit breaker metrics
circuit_breaker_state = Gauge(
    "pvsp_circuit_breaker_state",
    "Circuit breaker state (0=closed, 1=open, 2=half-open)",
    ["service"],
)

# Database connection pool metrics
db_pool_size = Gauge(
    "pvsp_db_pool_size",
    "Database connection pool size",
    ["state"],  # active, idle
)

# Redis connection metrics
redis_connections = Gauge(
    "pvsp_redis_connections",
    "Number of Redis connections",
    ["state"],  # active, idle
)

# Search metrics
search_requests_total = Counter(
    "pvsp_search_requests_total",
    "Total number of search requests",
    ["type"],  # keyword, vector, hybrid
)

search_duration_seconds = Histogram(
    "pvsp_search_duration_seconds",
    "Search request duration in seconds",
    ["type"],
)


class MetricsMiddleware:
    """FastAPI middleware to collect request metrics."""
    
    def __init__(self, app):
        """Initialize metrics middleware."""
        self.app = app
    
    async def __call__(self, scope, receive, send):
        """Process request and record metrics."""
        if scope["type"] == "http":
            method = scope["method"]
            path = scope["path"]
            
            # Normalize path (remove IDs for better aggregation)
            endpoint = self._normalize_path(path)
            
            start_time = None
            status = 500
            
            async def send_wrapper(message):
                nonlocal start_time, status
                if message["type"] == "http.response.start":
                    status = message["status"]
                await send(message)
            
            import time
            start_time = time.time()
            
            try:
                await self.app(scope, receive, send_wrapper)
            finally:
                if start_time:
                    duration = time.time() - start_time
                    request_duration_seconds.labels(method=method, endpoint=endpoint).observe(duration)
                    requests_total.labels(method=method, endpoint=endpoint, status=status).inc()
        else:
            await self.app(scope, receive, send)
    
    def _normalize_path(self, path: str) -> str:
        """Normalize path by replacing IDs with placeholders.
        
        Args:
            path: Request path
            
        Returns:
            Normalized path
        """
        import re
        # Replace UUIDs and numeric IDs
        path = re.sub(r"/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "/{id}", path)
        path = re.sub(r"/\d+", "/{id}", path)
        return path


def get_metrics() -> bytes:
    """Get Prometheus metrics in text format.
    
    Returns:
        Metrics in Prometheus text format
    """
    return generate_latest(REGISTRY)
