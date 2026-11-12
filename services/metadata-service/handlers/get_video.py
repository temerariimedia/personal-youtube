"""Get video handler."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.database import AsyncSessionLocal
from src.models import Video
from src.services.video import video_to_detail

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import metadata_pb2


async def handle_get_video(
    request: metadata_pb2.GetVideoRequest,
    context,
) -> metadata_pb2.GetVideoResponse:
    """Handle GetVideo RPC.
    
    Args:
        request: Get video request
        context: gRPC context
        
    Returns:
        Get video response
    """
    async with AsyncSessionLocal() as db:
        video = await db.get(Video, request.video_id)
        
        if not video:
            raise KeyError(f"Video {request.video_id} not found")
        
        # Convert to proto Video message
        video_proto = metadata_pb2.Video(
            id=video.id,
            title=video.title,
            description=video.description or "",
            slug=video.slug,
            tags=[tag.name for tag in video.tags],
            status=video.status,
            is_public=video.is_public,
            view_count=video.view_count or 0,
            duration=video.duration or 0,
            width=0,  # TODO: Get from video qualities
            height=0,  # TODO: Get from video qualities
            manifest_key=video.manifest_key or "",
            thumbnail_key=video.thumbnail_key or "",
        )
        
        return metadata_pb2.GetVideoResponse(video=video_proto)
