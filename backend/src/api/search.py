"""Search API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.models import Video, VideoStatus
from src.schemas.search import SearchResponse
from src.services.video import video_to_summary

router = APIRouter()


@router.get("/", response_model=SearchResponse)
async def search_videos(
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str = Query(..., min_length=1, description="Search query"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
) -> SearchResponse:
    """Search videos by title and description."""
    # Build search query
    search_term = f"%{q}%"

    query = select(Video).where(
        Video.is_public == True,
        Video.status == VideoStatus.READY.value,
        or_(
            Video.title.ilike(search_term),
            Video.description.ilike(search_term),
        ),
    )

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Calculate pagination
    pages = (total + per_page - 1) // per_page if total > 0 else 1
    offset = (page - 1) * per_page

    # Get videos with ordering (relevance by title match first)
    query = (
        query
        .order_by(
            # Prioritize title matches
            Video.title.ilike(search_term).desc(),
            Video.view_count.desc(),
            Video.created_at.desc(),
        )
        .offset(offset)
        .limit(per_page)
    )

    result = await db.execute(query)
    videos = result.scalars().all()

    return SearchResponse(
        query=q,
        results=[video_to_summary(v) for v in videos],
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )
