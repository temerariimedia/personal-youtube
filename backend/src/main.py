from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api import auth, playlists, search, upload, videos
from src.core.config import settings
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


app = FastAPI(
    title="PVSP API",
    description="Personal Video Streaming Platform API",
    version="1.0.0",
    lifespan=lifespan,
)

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


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": "PVSP API",
        "version": "1.0.0",
        "docs": "/docs",
    }
