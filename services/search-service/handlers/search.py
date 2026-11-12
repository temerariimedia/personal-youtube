"""Search handler for video search."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from services.search_service.handlers.search_client import get_es_client

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import search_pb2


async def handle_search(
    request: search_pb2.SearchRequest,
    context,
) -> search_pb2.SearchResponse:
    """Handle Search RPC.
    
    Args:
        request: Search request
        context: gRPC context
        
    Returns:
        Search response with results
    """
    es_client = await get_es_client()
    
    # Generate query embedding if vector search is enabled
    query_embedding = None
    if request.use_vector:
        from src.services.search.embeddings import embedding_generator
        query_embedding = embedding_generator.generate_embedding(request.query)
    
    # Perform hybrid search
    search_results = await es_client.hybrid_search(
        query_text=request.query,
        query_embedding=query_embedding,
        size=request.per_page * request.page,  # Get enough for pagination
        filters={
            "status": "ready",
            "is_public": True,
        },
    )
    
    # Apply pagination
    offset = (request.page - 1) * request.per_page
    paginated_results = search_results[offset : offset + request.per_page]
    total = len(search_results)
    
    # Convert to proto response
    results = []
    for result in paginated_results:
        results.append(
            search_pb2.SearchResult(
                video_id=result["video_id"],
                title=result.get("title", ""),
                description=result.get("description", ""),
                score=result.get("score", 0.0),
                slug=result.get("slug", ""),
            )
        )
    
    return search_pb2.SearchResponse(
        query=request.query,
        results=results,
        total=total,
        page=request.page,
        per_page=request.per_page,
    )
