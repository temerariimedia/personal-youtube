from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from src.schemas.video import VideoSummary


class PlaylistBase(BaseModel):
    title: str = Field(..., max_length=255)
    description: Optional[str] = None


class PlaylistCreate(PlaylistBase):
    video_ids: Optional[List[str]] = None


class PlaylistUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None


class PlaylistVideoAdd(BaseModel):
    video_id: str
    position: Optional[int] = None


class PlaylistVideoReorder(BaseModel):
    video_ids: List[str]  # Videos in new order


class PlaylistSummary(BaseModel):
    id: str
    title: str
    slug: str
    video_count: int
    thumbnail_url: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PlaylistVideoItem(BaseModel):
    position: int
    video: VideoSummary


class PlaylistDetail(PlaylistSummary):
    description: Optional[str] = None
    videos: List[PlaylistVideoItem] = []
    updated_at: datetime

    model_config = {"from_attributes": True}


class PlaylistListResponse(BaseModel):
    playlists: List[PlaylistSummary]
    total: int
