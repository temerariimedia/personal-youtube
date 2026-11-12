"""Delete handler for video deletion from search index."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from services.search_service.handlers.search_client import get_es_client

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import search_pb2


async def handle_delete_video(
    request: search_pb2.DeleteVideoRequest,
    context,
) -> search_pb2.DeleteVideoResponse:
    """Handle DeleteVideo RPC.
    
    Args:
        request: Delete video request
        context: gRPC context
        
    Returns:
        Delete video response
    """
    es_client = await get_es_client()
    
    # Delete video from index
    await es_client.delete_video(request.video_id)
    
    return search_pb2.DeleteVideoResponse(success=True)
