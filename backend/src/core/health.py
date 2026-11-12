"""Health check endpoints for Kubernetes."""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from src.core.database import engine
from src.core.config import settings

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    """Simple health check for load balancers."""
    return {"status": "healthy"}


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    """Kubernetes liveness probe - basic check that service is running."""
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness() -> JSONResponse:
    """Kubernetes readiness probe - check if service can handle requests.
    
    Checks:
    - Database connectivity
    - Redis connectivity (if configured)
    """
    checks = {
        "database": False,
        "redis": False,
    }
    all_healthy = True
    
    # Check database
    try:
        async with engine.begin() as conn:
            await conn.execute("SELECT 1")
        checks["database"] = True
    except Exception:
        all_healthy = False
    
    # Check Redis (optional)
    try:
        import redis.asyncio as redis
        redis_client = redis.from_url(settings.redis_url)
        await redis_client.ping()
        await redis_client.close()
        checks["redis"] = True
    except Exception:
        # Redis is optional, don't fail if unavailable
        pass
    
    if all_healthy:
        return JSONResponse(
            content={"status": "ready", "checks": checks},
            status_code=status.HTTP_200_OK,
        )
    else:
        return JSONResponse(
            content={"status": "not_ready", "checks": checks},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
