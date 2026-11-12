"""Redis HyperLogLog-based approximate view counter.

Replaces direct database updates with probabilistic data structures for scalability.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

import redis.asyncio as aioredis

from src.core.config import settings


class ViewCounter:
    """Approximate view counter using Redis HyperLogLog."""

    def __init__(self):
        """Initialize view counter."""
        self.redis_client: aioredis.Redis | None = None
        self.flush_interval = 30  # Flush to DB every 30 seconds
        self._flush_task: asyncio.Task | None = None

    async def connect(self) -> None:
        """Connect to Redis."""
        if self.redis_client is None:
            self.redis_client = await aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )

    async def disconnect(self) -> None:
        """Disconnect from Redis."""
        if self.redis_client:
            await self.redis_client.close()
            self.redis_client = None

    def _get_key(self, video_id: str) -> str:
        """Get Redis key for video view counter."""
        return f"video:views:{video_id}"

    def _get_user_key(self, video_id: str, user_id: str | None) -> str:
        """Get Redis key for user-specific view tracking."""
        if user_id:
            return f"video:views:{video_id}:user:{user_id}"
        return f"video:views:{video_id}:anonymous"

    async def increment_view(
        self,
        video_id: str,
        user_id: str | None = None,
        session_id: str | None = None,
    ) -> bool:
        """Increment view count using HyperLogLog.

        Args:
            video_id: Video ID
            user_id: User ID (if authenticated)
            session_id: Session ID for deduplication

        Returns:
            True if view was counted (not duplicate), False if duplicate
        """
        if self.redis_client is None:
            await self.connect()

        # Use HyperLogLog for approximate unique view counting
        key = self._get_key(video_id)

        # Create unique identifier for this view
        # Combine user_id or session_id with timestamp (rounded to minute)
        now = datetime.now(timezone.utc)
        minute_bucket = now.replace(second=0, microsecond=0).isoformat()

        if user_id:
            view_id = f"{user_id}:{minute_bucket}"
        elif session_id:
            view_id = f"{session_id}:{minute_bucket}"
        else:
            # Anonymous view - use IP or session
            view_id = f"anon:{minute_bucket}"

        # Add to HyperLogLog
        # PFADD returns 1 if element is new, 0 if already exists
        is_new = await self.redis_client.pfadd(key, view_id)

        # Also track in a set for exact counting (optional, for small videos)
        # This allows us to get exact counts for videos with < 1000 views
        exact_key = f"{key}:exact"
        if is_new:
            await self.redis_client.sadd(exact_key, view_id)
            # Expire exact set after 24 hours (switch to approximate after that)
            await self.redis_client.expire(exact_key, 86400)

        # Set expiration on HyperLogLog key (30 days)
        await self.redis_client.expire(key, 2592000)

        # Track per-user views for deduplication
        if user_id:
            user_key = self._get_user_key(video_id, user_id)
            await self.redis_client.sadd(user_key, minute_bucket)
            await self.redis_client.expire(user_key, 86400)  # 24 hours

        return bool(is_new)

    async def get_view_count(self, video_id: str, exact: bool = False) -> int:
        """Get approximate view count for a video.

        Args:
            video_id: Video ID
            exact: If True, try to get exact count (only works for small videos)

        Returns:
            Approximate view count
        """
        if self.redis_client is None:
            await self.connect()

        key = self._get_key(video_id)

        if exact:
            # Try exact count first (for videos with < 1000 views)
            exact_key = f"{key}:exact"
            exact_count = await self.redis_client.scard(exact_key)
            if exact_count > 0:
                return exact_count

        # Use HyperLogLog approximate count
        count = await self.redis_client.pfcount(key)
        return count

    async def flush_to_database(self, video_ids: list[str] | None = None) -> None:
        """Flush view counts from Redis to database.

        Args:
            video_ids: Specific video IDs to flush (None = all)
        """
        if self.redis_client is None:
            await self.connect()

        from src.core.database import AsyncSessionLocal
        from src.models import Video

        # Get all video keys if not specified
        if video_ids is None:
            pattern = "video:views:*"
            keys = []
            async for key in self.redis_client.scan_iter(match=pattern):
                if ":exact" not in key and ":user:" not in key:
                    keys.append(key)
            video_ids = [k.split(":")[-1] for k in keys]

        async with AsyncSessionLocal() as session:
            for video_id in video_ids:
                count = await self.get_view_count(video_id)
                if count > 0:
                    video = await session.get(Video, video_id)
                    if video:
                        # Update view count (eventual consistency)
                        video.view_count = count
                        await session.commit()

    async def start_flush_worker(self) -> None:
        """Start background worker to flush counts to database."""
        if self._flush_task and not self._flush_task.done():
            return

        async def flush_loop() -> None:
            while True:
                try:
                    await asyncio.sleep(self.flush_interval)
                    await self.flush_to_database()
                except Exception as e:
                    # Log error but continue
                    print(f"Error flushing view counts: {e}")

        self._flush_task = asyncio.create_task(flush_loop())

    async def stop_flush_worker(self) -> None:
        """Stop background flush worker."""
        if self._flush_task and not self._flush_task.done():
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass

    async def get_top_videos(self, limit: int = 10) -> list[tuple[str, int]]:
        """Get top videos by view count.

        Args:
            limit: Number of videos to return

        Returns:
            List of (video_id, view_count) tuples
        """
        if self.redis_client is None:
            await self.connect()

        pattern = "video:views:*"
        video_counts = []

        async for key in self.redis_client.scan_iter(match=pattern):
            if ":exact" not in key and ":user:" not in key:
                video_id = key.split(":")[-1]
                count = await self.get_view_count(video_id)
                video_counts.append((video_id, count))

        # Sort by count and return top N
        video_counts.sort(key=lambda x: x[1], reverse=True)
        return video_counts[:limit]


# Singleton instance
view_counter = ViewCounter()
