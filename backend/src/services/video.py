"""Video service - business logic for video operations."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.constants import MANIFEST_URL_EXPIRY, THUMBNAIL_URL_EXPIRY
from src.models import Video, VideoStatus
from src.schemas.video import VideoDetail, VideoListResponse, VideoSummary
from src.services.cdn import cdn_service


def video_to_summary(video: Video) -> VideoSummary:
    """Convert Video model to VideoSummary schema."""
    thumbnail_url = None
    if video.thumbnail_key:
        thumbnail_url = cdn_service.generate_signed_url(
            video.thumbnail_key, expires_in=THUMBNAIL_URL_EXPIRY
        )

    return VideoSummary(
        id=video.id,
        title=video.title,
        slug=video.slug,
        thumbnail_url=thumbnail_url,
        duration=video.duration,
        view_count=video.view_count,
        status=video.status,
        created_at=video.created_at,
    )


def video_to_detail(video: Video) -> VideoDetail:
    """Convert Video model to VideoDetail schema."""
    thumbnail_url = None
    manifest_url = None

    if video.thumbnail_key:
        thumbnail_url = cdn_service.generate_signed_url(
            video.thumbnail_key, expires_in=THUMBNAIL_URL_EXPIRY
        )

    if video.manifest_key and video.status == VideoStatus.READY.value:
        manifest_url = cdn_service.generate_signed_url(
            video.manifest_key, expires_in=MANIFEST_URL_EXPIRY
        )

    return VideoDetail(
        id=video.id,
        title=video.title,
        slug=video.slug,
        description=video.description,
        thumbnail_url=thumbnail_url,
        manifest_url=manifest_url,
        duration=video.duration,
        view_count=video.view_count,
        status=video.status,
        tags=[{"id": t.id, "name": t.name, "slug": t.slug} for t in video.tags],
        qualities=[
            {
                "id": q.id,
                "quality": q.quality,
                "width": q.width,
                "height": q.height,
                "bitrate": q.bitrate,
            }
            for q in video.qualities
        ],
        is_public=video.is_public,
        published_at=video.published_at,
        created_at=video.created_at,
        updated_at=video.updated_at,
    )


async def list_videos(
    db: AsyncSession,
    page: int = 1,
    per_page: int = 20,
    tag: str | None = None,
) -> VideoListResponse:
    """List public, ready videos with pagination."""
    query = select(Video).where(
        Video.is_public == True,
        Video.status == VideoStatus.READY.value,
    )

    if tag:
        query = query.join(Video.tags).where(Video.tags.any(slug=tag))

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    pages = (total + per_page - 1) // per_page if total > 0 else 1
    offset = (page - 1) * per_page

    query = (
        query
        .order_by(Video.published_at.desc().nullsfirst(), Video.created_at.desc())
        .offset(offset)
        .limit(per_page)
    )

    result = await db.execute(query)
    videos = result.scalars().all()

    return VideoListResponse(
        videos=[video_to_summary(v) for v in videos],
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )


async def get_video_by_id_or_slug(db: AsyncSession, video_id: str) -> Video | None:
    """Get video by ID or slug with related data."""
    query = (
        select(Video)
        .options(selectinload(Video.tags), selectinload(Video.qualities))
        .where((Video.id == video_id) | (Video.slug == video_id))
    )
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def increment_view_count(db: AsyncSession, video_id: str) -> int | None:
    """Increment view count and return new count.

    DEPRECATED: Use view_counter service instead for scalable counting.
    This method is kept for backward compatibility.
    """
    from src.services.stats.view_counter import view_counter

    # Use approximate counter instead of direct DB update
    await view_counter.increment_view(video_id)
    count = await view_counter.get_view_count(video_id)

    # Optionally update DB for eventual consistency
    query = select(Video).where(Video.id == video_id)
    result = await db.execute(query)
    video = result.scalar_one_or_none()

    if video:
        video.view_count = count
        await db.commit()

    return count
