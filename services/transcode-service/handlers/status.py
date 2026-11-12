"""Status handler for transcoding status tracking."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from src.core.database import AsyncSessionLocal
from src.models import Video

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import transcode_pb2


async def handle_get_status(
    request: transcode_pb2.GetStatusRequest,
    context,
) -> transcode_pb2.GetStatusResponse:
    """Handle GetStatus RPC for transcoding status.
    
    Args:
        request: Get status request
        context: gRPC context
        
    Returns:
        Get status response
    """
    async with AsyncSessionLocal() as db:
        video = await db.get(Video, request.video_id)
        
        if not video:
            raise KeyError(f"Video {request.video_id} not found")
        
        # Calculate progress (simplified - would use Redis for actual progress tracking)
        progress = 0.0
        if video.status == "ready":
            progress = 1.0
        elif video.status == "processing":
            progress = 0.5  # TODO: Get actual progress from Redis
        
        return transcode_pb2.GetStatusResponse(
            video_id=video.id,
            status=video.status,
            progress=progress,
            error_message=video.error_message or "",
        )
