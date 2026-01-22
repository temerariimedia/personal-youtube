"""
Seed database with sample data for development.

Usage: python -m src.scripts.seed
"""

import asyncio
import re
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import AsyncSessionLocal
from src.models import Playlist, PlaylistVideo, Tag, Video, VideoQuality, VideoStatus


def slugify(text: str) -> str:
    """Convert text to URL-friendly slug."""
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[-\s]+", "-", text)
    return text.strip("-")


SAMPLE_TAGS = [
    "technology",
    "tutorial",
    "music",
    "gaming",
    "education",
    "entertainment",
    "science",
    "cooking",
    "travel",
    "sports",
]

SAMPLE_VIDEOS = [
    {
        "title": "Getting Started with Python",
        "description": "A comprehensive introduction to Python programming for beginners. Learn the basics of syntax, variables, and control flow.",
        "tags": ["technology", "tutorial", "education"],
        "duration": 1845,  # 30:45
        "view_count": 15420,
    },
    {
        "title": "Building Modern Web Applications",
        "description": "Learn how to build scalable web applications using modern frameworks and best practices.",
        "tags": ["technology", "tutorial"],
        "duration": 2530,  # 42:10
        "view_count": 8932,
    },
    {
        "title": "Understanding Machine Learning Basics",
        "description": "An introduction to machine learning concepts, algorithms, and practical applications.",
        "tags": ["technology", "science", "education"],
        "duration": 3600,  # 1:00:00
        "view_count": 23456,
    },
    {
        "title": "Top 10 Cooking Tips for Beginners",
        "description": "Essential cooking tips that every beginner should know. From knife skills to seasoning.",
        "tags": ["cooking", "tutorial"],
        "duration": 920,  # 15:20
        "view_count": 45678,
    },
    {
        "title": "Epic Gaming Moments Compilation",
        "description": "The most incredible gaming moments captured on video. Prepare to be amazed!",
        "tags": ["gaming", "entertainment"],
        "duration": 1200,  # 20:00
        "view_count": 89012,
    },
    {
        "title": "Relaxing Nature Sounds for Study",
        "description": "Calming nature sounds to help you focus while studying or working.",
        "tags": ["music", "education"],
        "duration": 7200,  # 2:00:00
        "view_count": 156789,
    },
    {
        "title": "Travel Vlog: Exploring Japan",
        "description": "Join me on an adventure through the beautiful landscapes and culture of Japan.",
        "tags": ["travel", "entertainment"],
        "duration": 2400,  # 40:00
        "view_count": 34567,
    },
    {
        "title": "Football Highlights of the Week",
        "description": "All the best goals and plays from this week's matches.",
        "tags": ["sports", "entertainment"],
        "duration": 1500,  # 25:00
        "view_count": 67890,
    },
]

SAMPLE_PLAYLISTS = [
    {
        "title": "Learn to Code",
        "description": "A collection of programming tutorials for beginners.",
        "videos": [0, 1, 2],  # Indices into SAMPLE_VIDEOS
    },
    {
        "title": "Relaxation & Focus",
        "description": "Videos to help you relax and concentrate.",
        "videos": [5, 6],
    },
]


async def seed_tags(session: AsyncSession) -> dict[str, Tag]:
    """Create sample tags."""
    tags = {}
    for name in SAMPLE_TAGS:
        tag = Tag(
            id=str(uuid4()),
            name=name.title(),
            slug=slugify(name),
        )
        session.add(tag)
        tags[name] = tag
    await session.flush()
    return tags


async def seed_videos(
    session: AsyncSession, tags: dict[str, Tag]
) -> list[Video]:
    """Create sample videos with qualities."""
    videos = []

    for i, video_data in enumerate(SAMPLE_VIDEOS):
        video_id = str(uuid4())
        slug = slugify(video_data["title"])

        video = Video(
            id=video_id,
            title=video_data["title"],
            description=video_data["description"],
            slug=f"{slug}-{video_id[:8]}",
            duration=video_data["duration"],
            width=1920,
            height=1080,
            status=VideoStatus.READY.value,
            view_count=video_data["view_count"],
            is_public=True,
            published_at=datetime.now(timezone.utc),
            manifest_key=f"videos/{video_id}/manifest.m3u8",
            thumbnail_key=f"videos/{video_id}/thumbnail.jpg",
        )

        # Add tags
        for tag_name in video_data["tags"]:
            if tag_name in tags:
                video.tags.append(tags[tag_name])

        # Add quality variants
        qualities = [
            ("360p", 640, 360, 800),
            ("720p", 1280, 720, 2500),
            ("1080p", 1920, 1080, 5000),
        ]

        for quality, width, height, bitrate in qualities:
            vq = VideoQuality(
                id=str(uuid4()),
                video_id=video_id,
                quality=quality,
                width=width,
                height=height,
                bitrate=bitrate,
                s3_key=f"videos/{video_id}/{quality}/playlist.m3u8",
            )
            video.qualities.append(vq)

        session.add(video)
        videos.append(video)

    await session.flush()
    return videos


async def seed_playlists(
    session: AsyncSession, videos: list[Video]
) -> list[Playlist]:
    """Create sample playlists."""
    playlists = []

    for playlist_data in SAMPLE_PLAYLISTS:
        playlist_id = str(uuid4())
        slug = slugify(playlist_data["title"])

        playlist = Playlist(
            id=playlist_id,
            title=playlist_data["title"],
            description=playlist_data["description"],
            slug=f"{slug}-{playlist_id[:8]}",
        )

        session.add(playlist)
        await session.flush()

        # Add videos to playlist
        for position, video_idx in enumerate(playlist_data["videos"]):
            pv = PlaylistVideo(
                playlist_id=playlist_id,
                video_id=videos[video_idx].id,
                position=position,
            )
            session.add(pv)

        playlists.append(playlist)

    await session.flush()
    return playlists


async def main() -> None:
    """Main seed function."""
    print("Starting database seed...")

    async with AsyncSessionLocal() as session:
        try:
            # Seed data
            print("Creating tags...")
            tags = await seed_tags(session)
            print(f"  Created {len(tags)} tags")

            print("Creating videos...")
            videos = await seed_videos(session, tags)
            print(f"  Created {len(videos)} videos")

            print("Creating playlists...")
            playlists = await seed_playlists(session, videos)
            print(f"  Created {len(playlists)} playlists")

            # Commit all changes
            await session.commit()
            print("\nSeed completed successfully!")

        except Exception as e:
            await session.rollback()
            print(f"Error seeding database: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(main())
