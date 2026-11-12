from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api import auth, playlists, search, upload, videos
from src.core.config import settings
from src.core.logging import configure_logging, CorrelationIDMiddleware
from src.core.metrics import MetricsMiddleware, get_metrics
from src.core.tracing import configure_tracing
from src.core.health import router as health_router
from src.core.database import engine
from src.models import Base


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Startup: create tables if they don't exist (dev only)
    if settings.environment == "development":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown: close connections
    await engine.dispose()


# Configure logging
configure_logging(
    log_level=settings.log_level,
    log_format=settings.log_format,
    service_name=settings.service_name,
)

# Configure tracing
configure_tracing(service_name=settings.service_name)

app = FastAPI(
    title="PVSP API",
    description="Personal Video Streaming Platform API",
    version="1.0.0",
    lifespan=lifespan,
)

# Correlation ID middleware (must be first)
app.add_middleware(CorrelationIDMiddleware)

# Metrics middleware
app.add_middleware(MetricsMiddleware)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(videos.router, prefix="/videos", tags=["videos"])
app.include_router(playlists.router, prefix="/playlists", tags=["playlists"])
app.include_router(search.router, prefix="/search", tags=["search"])
app.include_router(upload.router, prefix="/upload", tags=["upload"])
app.include_router(auth.router, prefix="/auth", tags=["auth"])

# Health check endpoints
app.include_router(health_router)


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    from fastapi.responses import Response
    return Response(content=get_metrics(), media_type="text/plain")


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": "PVSP API",
        "version": "1.0.0",
        "docs": "/docs",
    }
