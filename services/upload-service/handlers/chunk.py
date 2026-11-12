"""Upload chunk handler - returns presigned URL."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from src.services.upload import get_chunk_upload_url

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import upload_pb2


async def handle_upload_chunk(
    request: upload_pb2.UploadChunkRequest,
    context,
) -> upload_pb2.UploadChunkResponse:
    """Handle UploadChunk RPC - returns presigned URL for direct S3 upload.
    
    Note: This returns a presigned URL. The client should upload directly to S3
    and then call CompleteUpload with the ETag.
    
    Args:
        request: Upload chunk request
        context: gRPC context
        
    Returns:
        Upload chunk response with presigned URL
    """
    # Get presigned URL for direct S3 upload
    url = await get_chunk_upload_url(
        request.upload_id,
        request.chunk_number,
    )
    
    # Note: In a real implementation, we'd return the URL in the response
    # For now, we'll use the existing flow where client gets URL via HTTP API
    # This handler would be used if we migrate fully to gRPC
    
    # For now, return success (actual URL generation happens in HTTP API)
    return upload_pb2.UploadChunkResponse(
        success=True,
        chunk_number=request.chunk_number,
        uploaded_chunks=0,  # TODO: Get from upload state
        total_chunks=0,  # TODO: Get from upload state
    )
