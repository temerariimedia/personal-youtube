"""Process chunk handler for distributed transcoding."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import transcode_pb2


async def handle_process_chunk(
    request: transcode_pb2.ProcessChunkRequest,
    context,
) -> transcode_pb2.ProcessChunkResponse:
    """Handle ProcessChunk RPC for distributed chunk processing.
    
    Args:
        request: Process chunk request
        context: gRPC context
        
    Returns:
        Process chunk response
    """
    # Import backend chunk processing logic
    from src.tasks.transcode import process_chunk
    
    # Process chunk
    result = await process_chunk(
        video_id=request.video_id,
        chunk_index=request.chunk_index,
        chunk_s3_key=request.chunk_s3_key,
        quality=request.quality,
        preset=dict(request.preset),
    )
    
    return transcode_pb2.ProcessChunkResponse(
        chunk_index=result["chunk_index"],
        status=result["status"],
        result_s3_key=result["result_s3_key"],
    )
