"""Playlist service - business logic for playlist operations."""

from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.constants import THUMBNAIL_URL_EXPIRY
from src.core.utils import slugify
from src.models import Playlist, PlaylistVideo, Video, VideoStatus
from src.schemas.playlist import (
    PlaylistCreate,
    PlaylistDetail,
    PlaylistListResponse,
    PlaylistSummary,
    PlaylistUpdate,
    PlaylistVideoItem,
)
from src.services.cdn import cdn_service
from src.services.video import video_to_summary


def playlist_to_summary(
    playlist: Playlist,
    video_count: int = 0,
    thumbnail_url: str | None = None,
) -> PlaylistSummary:
    """Convert Playlist model to PlaylistSummary schema."""
    return PlaylistSummary(
        id=playlist.id,
        title=playlist.title,
        slug=playlist.slug,
        video_count=video_count,
        thumbnail_url=thumbnail_url,
        created_at=playlist.created_at,
    )


async def list_playlists(db: AsyncSession) -> PlaylistListResponse:
    """List all playlists with video counts."""
    query = (
        select(Playlist, func.count(PlaylistVideo.video_id).label("video_count"))
        .outerjoin(PlaylistVideo)
        .group_by(Playlist.id)
        .order_by(Playlist.created_at.desc())
    )

    result = await db.execute(query)
    rows = result.all()

    playlists = []
    for playlist, video_count in rows:
        thumbnail_url = None
        if video_count > 0:
            first_video_query = (
                select(Video.thumbnail_key)
                .join(PlaylistVideo)
                .where(
                    PlaylistVideo.playlist_id == playlist.id,
                    Video.status == VideoStatus.READY.value,
                )
                .order_by(PlaylistVideo.position)
                .limit(1)
            )
            first_video_result = await db.execute(first_video_query)
            thumbnail_key = first_video_result.scalar_one_or_none()
            if thumbnail_key:
                thumbnail_url = cdn_service.generate_signed_url(
                    thumbnail_key, expires_in=THUMBNAIL_URL_EXPIRY
                )

        playlists.append(playlist_to_summary(playlist, video_count, thumbnail_url))

    return PlaylistListResponse(playlists=playlists, total=len(playlists))


async def get_playlist_by_id_or_slug(
    db: AsyncSession, playlist_id: str
) -> Playlist | None:
    """Get playlist by ID or slug with videos."""
    query = (
        select(Playlist)
        .options(selectinload(Playlist.videos).selectinload(PlaylistVideo.video))
        .where((Playlist.id == playlist_id) | (Playlist.slug == playlist_id))
    )
    result = await db.execute(query)
    return result.scalar_one_or_none()


def build_playlist_detail(playlist: Playlist) -> PlaylistDetail:
    """Build PlaylistDetail from Playlist model."""
    videos = []
    thumbnail_url = None

    sorted_playlist_videos = sorted(playlist.videos, key=lambda pv: pv.position)
    for pv in sorted_playlist_videos:
        if pv.video and pv.video.status == VideoStatus.READY.value:
            summary = video_to_summary(pv.video)
            videos.append(PlaylistVideoItem(position=pv.position, video=summary))
            if thumbnail_url is None and summary.thumbnail_url:
                thumbnail_url = summary.thumbnail_url

    return PlaylistDetail(
        id=playlist.id,
        title=playlist.title,
        slug=playlist.slug,
        description=playlist.description,
        video_count=len(videos),
        thumbnail_url=thumbnail_url,
        videos=videos,
        created_at=playlist.created_at,
        updated_at=playlist.updated_at,
    )


async def create_playlist(
    db: AsyncSession, data: PlaylistCreate
) -> PlaylistSummary:
    """Create a new playlist."""
    playlist_id = str(uuid4())
    slug = f"{slugify(data.title)}-{playlist_id[:8]}"

    playlist = Playlist(
        id=playlist_id,
        title=data.title,
        description=data.description,
        slug=slug,
    )

    db.add(playlist)
    await db.flush()

    if data.video_ids:
        for position, video_id in enumerate(data.video_ids):
            pv = PlaylistVideo(
                playlist_id=playlist_id,
                video_id=video_id,
                position=position,
            )
            db.add(pv)

    await db.commit()
    return playlist_to_summary(playlist, len(data.video_ids or []))


async def update_playlist(
    db: AsyncSession, playlist: Playlist, data: PlaylistUpdate
) -> PlaylistSummary:
    """Update an existing playlist."""
    if data.title is not None:
        playlist.title = data.title
        playlist.slug = f"{slugify(data.title)}-{playlist.id[:8]}"

    if data.description is not None:
        playlist.description = data.description

    await db.commit()

    count_query = select(func.count()).where(
        PlaylistVideo.playlist_id == playlist.id
    )
    video_count = (await db.execute(count_query)).scalar() or 0

    return playlist_to_summary(playlist, video_count)


async def delete_playlist(db: AsyncSession, playlist: Playlist) -> None:
    """Delete a playlist."""
    await db.delete(playlist)
    await db.commit()


async def add_video_to_playlist(
    db: AsyncSession, playlist_id: str, video_id: str, position: int | None = None
) -> int:
    """Add a video to a playlist, returns the position."""
    max_position_query = select(func.max(PlaylistVideo.position)).where(
        PlaylistVideo.playlist_id == playlist_id
    )
    max_position = (await db.execute(max_position_query)).scalar() or -1

    final_position = position if position is not None else max_position + 1

    pv = PlaylistVideo(
        playlist_id=playlist_id,
        video_id=video_id,
        position=final_position,
    )

    db.add(pv)
    await db.commit()
    return final_position


async def remove_video_from_playlist(
    db: AsyncSession, playlist_id: str, video_id: str
) -> bool:
    """Remove a video from a playlist, returns True if found."""
    query = select(PlaylistVideo).where(
        PlaylistVideo.playlist_id == playlist_id,
        PlaylistVideo.video_id == video_id,
    )
    result = await db.execute(query)
    pv = result.scalar_one_or_none()

    if not pv:
        return False

    await db.delete(pv)
    await db.commit()
    return True


async def reorder_playlist_videos(
    db: AsyncSession, playlist_id: str, video_ids: list[str]
) -> None:
    """Reorder videos in a playlist."""
    query = select(PlaylistVideo).where(PlaylistVideo.playlist_id == playlist_id)
    result = await db.execute(query)
    playlist_videos = {pv.video_id: pv for pv in result.scalars().all()}

    for position, video_id in enumerate(video_ids):
        if video_id in playlist_videos:
            playlist_videos[video_id].position = position

    await db.commit()
