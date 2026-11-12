"""Delete video handler."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.database import AsyncSessionLocal
from src.models import Video
from services.shared.grpc_clients import grpc_clients

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import metadata_pb2


async def handle_delete_video(
    request: metadata_pb2.DeleteVideoRequest,
    context,
) -> metadata_pb2.DeleteVideoResponse:
    """Handle DeleteVideo RPC.
    
    Args:
        request: Delete video request
        context: gRPC context
        
    Returns:
        Delete video response
    """
    async with AsyncSessionLocal() as db:
        video = await db.get(Video, request.video_id)
        
        if not video:
            raise KeyError(f"Video {request.video_id} not found")
        
        # Delete from search index first
        try:
            search_client = grpc_clients.get_search_client()
            sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
            from proto.generated import search_pb2
            
            await search_client.DeleteVideo(
                search_pb2.DeleteVideoRequest(video_id=request.video_id)
            )
        except Exception as e:
            # Log error but continue with deletion
            import logging
            logging.error(f"Failed to delete video from search index: {e}")
        
        # Delete video from database
        await db.delete(video)
        await db.commit()
        
        return metadata_pb2.DeleteVideoResponse(success=True)
