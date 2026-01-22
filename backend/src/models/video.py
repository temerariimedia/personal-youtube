from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from src.models.tag import Tag


class VideoStatus(str, Enum):
    PENDING = "pending"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Video(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "videos"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)

    # File information
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    s3_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Video metadata
    duration: Mapped[int | None] = mapped_column(Integer, nullable=True)  # seconds
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Processing status
    status: Mapped[str] = mapped_column(
        String(20), default=VideoStatus.PENDING.value, nullable=False, index=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Manifest path (HLS)
    manifest_key: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Thumbnails
    thumbnail_key: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Statistics
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Visibility
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    tags: Mapped[List["Tag"]] = relationship(
        "Tag", secondary="video_tags", back_populates="videos"
    )
    qualities: Mapped[List["VideoQuality"]] = relationship(
        "VideoQuality", back_populates="video", cascade="all, delete-orphan"
    )


class VideoQuality(Base, UUIDMixin):
    __tablename__ = "video_qualities"

    video_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False
    )
    quality: Mapped[str] = mapped_column(String(10), nullable=False)  # 360p, 720p, 1080p
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    bitrate: Mapped[int] = mapped_column(Integer, nullable=False)  # kbps
    s3_key: Mapped[str] = mapped_column(String(512), nullable=False)

    # Relationship
    video: Mapped["Video"] = relationship("Video", back_populates="qualities")


class VideoTag(Base):
    __tablename__ = "video_tags"

    video_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("videos.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tag_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )
