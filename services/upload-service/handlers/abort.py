"""Abort upload handler."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.database import AsyncSessionLocal
from src.services.upload import abort_upload

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import upload_pb2


async def handle_abort_upload(
    request: upload_pb2.AbortUploadRequest,
    context,
) -> upload_pb2.AbortUploadResponse:
    """Handle AbortUpload RPC.
    
    Args:
        request: Abort upload request
        context: gRPC context
        
    Returns:
        Abort upload response
    """
    async with AsyncSessionLocal() as db:
        # Abort upload
        await abort_upload(db, request.upload_id)
        
        return upload_pb2.AbortUploadResponse(success=True)
