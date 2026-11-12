"""List videos handler."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.database import AsyncSessionLocal
from src.models import Video, VideoStatus
from src.services.video import video_to_summary

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import metadata_pb2


async def handle_list_videos(
    request: metadata_pb2.ListVideosRequest,
    context,
) -> metadata_pb2.ListVideosResponse:
    """Handle ListVideos RPC.
    
    Args:
        request: List videos request
        context: gRPC context
        
    Returns:
        List videos response
    """
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload
        
        query = select(Video).where(
            Video.is_public == True,
            Video.status == VideoStatus.READY.value,
        )
        
        # Filter by tag if provided
        if request.tag:
            from src.models import Tag
            query = query.join(Video.tags).where(Tag.name == request.tag)
        
        # Get total count
        from sqlalchemy import func
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar() or 0
        
        # Apply pagination
        offset = (request.page - 1) * request.per_page
        query = query.options(selectinload(Video.tags)).offset(offset).limit(request.per_page)
        
        result = await db.execute(query)
        videos = result.scalars().all()
        
        # Convert to proto Video messages
        video_protos = []
        for video in videos:
            video_protos.append(
                metadata_pb2.Video(
                    id=video.id,
                    title=video.title,
                    description=video.description or "",
                    slug=video.slug,
                    tags=[tag.name for tag in video.tags],
                    status=video.status,
                    is_public=video.is_public,
                    view_count=video.view_count or 0,
                    duration=video.duration or 0,
                    width=0,
                    height=0,
                    manifest_key=video.manifest_key or "",
                    thumbnail_key=video.thumbnail_key or "",
                )
            )
        
        return metadata_pb2.ListVideosResponse(
            videos=video_protos,
            total=total,
            page=request.page,
            per_page=request.per_page,
        )
