"""Playlist API endpoints - thin routes that delegate to services."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import AdminDep
from src.core.database import get_db
from src.models import Playlist, Video
from src.schemas.playlist import (
    PlaylistCreate,
    PlaylistDetail,
    PlaylistListResponse,
    PlaylistSummary,
    PlaylistUpdate,
    PlaylistVideoAdd,
    PlaylistVideoReorder,
)
from src.services import playlist as playlist_service

router = APIRouter()


@router.get("/", response_model=PlaylistListResponse)
async def list_playlists(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PlaylistListResponse:
    """List all playlists."""
    return await playlist_service.list_playlists(db)


@router.get("/{playlist_id}", response_model=PlaylistDetail)
async def get_playlist(
    playlist_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PlaylistDetail:
    """Get playlist details by ID or slug."""
    playlist = await playlist_service.get_playlist_by_id_or_slug(db, playlist_id)

    if not playlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Playlist not found",
        )

    return playlist_service.build_playlist_detail(playlist)


@router.post("/", response_model=PlaylistSummary, status_code=status.HTTP_201_CREATED)
async def create_playlist(
    data: PlaylistCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> PlaylistSummary:
    """Create a new playlist (admin only)."""
    return await playlist_service.create_playlist(db, data)


@router.put("/{playlist_id}", response_model=PlaylistSummary)
async def update_playlist(
    playlist_id: str,
    data: PlaylistUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> PlaylistSummary:
    """Update a playlist (admin only)."""
    query = select(Playlist).where(Playlist.id == playlist_id)
    result = await db.execute(query)
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Playlist not found",
        )

    return await playlist_service.update_playlist(db, playlist, data)


@router.delete("/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_playlist(
    playlist_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> None:
    """Delete a playlist (admin only)."""
    query = select(Playlist).where(Playlist.id == playlist_id)
    result = await db.execute(query)
    playlist = result.scalar_one_or_none()

    if not playlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Playlist not found",
        )

    await playlist_service.delete_playlist(db, playlist)


@router.post("/{playlist_id}/videos", status_code=status.HTTP_201_CREATED)
async def add_video_to_playlist(
    playlist_id: str,
    data: PlaylistVideoAdd,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> dict:
    """Add a video to a playlist (admin only)."""
    # Verify playlist exists
    playlist = (await db.execute(
        select(Playlist).where(Playlist.id == playlist_id)
    )).scalar_one_or_none()

    if not playlist:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Playlist not found")

    # Verify video exists
    video = (await db.execute(
        select(Video).where(Video.id == data.video_id)
    )).scalar_one_or_none()

    if not video:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")

    position = await playlist_service.add_video_to_playlist(
        db, playlist_id, data.video_id, data.position
    )
    return {"success": True, "position": position}


@router.delete("/{playlist_id}/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_video_from_playlist(
    playlist_id: str,
    video_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> None:
    """Remove a video from a playlist (admin only)."""
    found = await playlist_service.remove_video_from_playlist(db, playlist_id, video_id)

    if not found:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not in playlist",
        )


@router.put("/{playlist_id}/videos/reorder")
async def reorder_playlist_videos(
    playlist_id: str,
    data: PlaylistVideoReorder,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> dict:
    """Reorder videos in a playlist (admin only)."""
    await playlist_service.reorder_playlist_videos(db, playlist_id, data.video_ids)
    return {"success": True}
