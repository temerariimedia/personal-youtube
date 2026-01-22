from typing import TYPE_CHECKING, List

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from src.models.video import Video


class Playlist(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "playlists"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)

    # Relationships
    videos: Mapped[List["PlaylistVideo"]] = relationship(
        "PlaylistVideo", back_populates="playlist", cascade="all, delete-orphan"
    )


class PlaylistVideo(Base):
    __tablename__ = "playlist_videos"

    playlist_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("playlists.id", ondelete="CASCADE"),
        primary_key=True,
    )
    video_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("videos.id", ondelete="CASCADE"),
        primary_key=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Relationships
    playlist: Mapped["Playlist"] = relationship("Playlist", back_populates="videos")
    video: Mapped["Video"] = relationship("Video")
