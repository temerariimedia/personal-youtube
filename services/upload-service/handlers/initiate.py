"""Initiate upload handler."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.database import AsyncSessionLocal
from src.services.upload import initiate_upload
from src.schemas.video import UploadInitiateRequest

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import upload_pb2


async def handle_initiate_upload(
    request: upload_pb2.InitiateUploadRequest,
    context,
) -> upload_pb2.InitiateUploadResponse:
    """Handle InitiateUpload RPC.
    
    Args:
        request: Initiate upload request
        context: gRPC context
        
    Returns:
        Initiate upload response
    """
    async with AsyncSessionLocal() as db:
        # Convert proto request to schema
        initiate_request = UploadInitiateRequest(
            filename=request.filename,
            file_size=request.file_size,
            content_type=request.content_type,
        )
        
        # Initiate upload
        response = await initiate_upload(db, initiate_request)
        
        return upload_pb2.InitiateUploadResponse(
            upload_id=response.upload_id,
            video_id=response.video_id,
            chunk_size=response.chunk_size,
            total_chunks=response.total_chunks,
        )
