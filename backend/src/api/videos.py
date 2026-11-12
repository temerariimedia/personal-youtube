"""Video API endpoints - thin routes that delegate to services."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from src.core.database import get_db
from src.schemas.video import VideoDetail, VideoListResponse
from src.services import video as video_service

router = APIRouter()


@router.get("/", response_model=VideoListResponse)
async def list_videos(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1),
    per_page: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    tag: str | None = None,
) -> VideoListResponse:
    """List all public videos with pagination."""
    return await video_service.list_videos(db, page, per_page, tag)


@router.get("/{video_id}", response_model=VideoDetail)
async def get_video(
    video_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> VideoDetail:
    """Get video details by ID or slug."""
    video = await video_service.get_video_by_id_or_slug(db, video_id)

    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )

    if not video.is_public:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Video is not public",
        )

    return video_service.video_to_detail(video)


@router.post("/{video_id}/view")
async def track_view(
    video_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user_id: str | None = None,
    session_id: str | None = None,
) -> dict:
    """Track a video view using approximate counter.

    Uses Redis HyperLogLog for scalable view counting.
    """
    from src.services.stats.view_counter import view_counter

    # Verify video exists
    video = await video_service.get_video_by_id_or_slug(db, video_id)
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )

    # Increment view count using HyperLogLog
    is_new = await view_counter.increment_view(video_id, user_id, session_id)

    # Get current approximate count
    view_count = await view_counter.get_view_count(video_id)

    return {
        "success": True,
        "view_count": view_count,
        "is_new_view": is_new,
    }
