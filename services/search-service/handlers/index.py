"""Index handler for video indexing."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from services.search_service.handlers.search_client import get_es_client

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import search_pb2


async def handle_index_video(
    request: search_pb2.IndexVideoRequest,
    context,
) -> search_pb2.IndexVideoResponse:
    """Handle IndexVideo RPC.
    
    Args:
        request: Index video request
        context: gRPC context
        
    Returns:
        Index video response
    """
    es_client = await get_es_client()
    
    # Generate embeddings
    from src.services.search.embeddings import embedding_generator
    
    embeddings = embedding_generator.generate_video_embeddings(
        title=request.title,
        description=request.description if request.description else None,
        tags=list(request.tags) if request.tags else None,
    )
    
    # Prepare video data for indexing
    video_data = {
        "video_id": request.video_id,
        "title": request.title,
        "description": request.description or "",
        "tags": list(request.tags),
        "slug": request.metadata.get("slug", ""),
        "status": request.metadata.get("status", "pending"),
        "is_public": request.metadata.get("is_public", "false").lower() == "true",
        "view_count": int(request.metadata.get("view_count", "0")),
        "duration": int(request.metadata.get("duration", "0")),
        "width": int(request.metadata.get("width", "0")),
        "height": int(request.metadata.get("height", "0")),
        "title.vector": embeddings["title_embedding"],
        "description.vector": embeddings["description_embedding"],
    }
    
    # Index video
    await es_client.index_video(video_data)
    
    return search_pb2.IndexVideoResponse(success=True)
