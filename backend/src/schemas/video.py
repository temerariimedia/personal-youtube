from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from src.models.video import VideoStatus


class TagBase(BaseModel):
    name: str = Field(..., max_length=100)


class TagCreate(TagBase):
    pass


class TagResponse(TagBase):
    id: str
    slug: str

    model_config = {"from_attributes": True}


class VideoQualityResponse(BaseModel):
    id: str
    quality: str
    width: int
    height: int
    bitrate: int

    model_config = {"from_attributes": True}


class VideoBase(BaseModel):
    title: str = Field(..., max_length=255)
    description: Optional[str] = None


class VideoCreate(VideoBase):
    tags: Optional[List[str]] = None  # Tag names


class VideoUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    is_public: Optional[bool] = None
    tags: Optional[List[str]] = None


class VideoSummary(BaseModel):
    id: str
    title: str
    slug: str
    thumbnail_url: Optional[str] = None
    duration: Optional[int] = None
    view_count: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class VideoDetail(VideoSummary):
    description: Optional[str] = None
    manifest_url: Optional[str] = None
    tags: List[TagResponse] = []
    qualities: List[VideoQualityResponse] = []
    is_public: bool
    published_at: Optional[datetime] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class VideoListResponse(BaseModel):
    videos: List[VideoSummary]
    total: int
    page: int
    per_page: int
    pages: int


class UploadInitiateRequest(BaseModel):
    filename: str
    file_size: int
    content_type: str


class UploadInitiateResponse(BaseModel):
    upload_id: str
    video_id: str
    chunk_size: int
    total_chunks: int


class UploadChunkResponse(BaseModel):
    success: bool
    chunk_number: int
    uploaded_chunks: int
    total_chunks: int


class UploadChunkCompleteRequest(BaseModel):
    etag: str = Field(..., description="ETag from S3 upload response")


class UploadCompleteRequest(BaseModel):
    title: str = Field(..., max_length=255)
    description: Optional[str] = None
    tags: Optional[List[str]] = None


class UploadCompleteResponse(BaseModel):
    success: bool
    video_id: str
    status: str
