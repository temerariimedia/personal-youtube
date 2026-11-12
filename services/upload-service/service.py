"""Upload Service implementation."""

import sys
from pathlib import Path

# Add proto generated directory to path
sys.path.insert(0, str(Path(__file__).parent / "proto" / "generated"))

from services.shared.error_handling import handle_grpc_error
from services.upload_service.handlers.initiate import handle_initiate_upload
from services.upload_service.handlers.chunk import handle_upload_chunk
from services.upload_service.handlers.complete import handle_complete_upload
from services.upload_service.handlers.abort import handle_abort_upload

# Import generated proto code
try:
    from proto.generated import upload_pb2, upload_pb2_grpc
except ImportError:
    print("Error: Generated proto code not found. Run: python services/scripts/generate_protos.py")
    sys.exit(1)


class UploadServiceServicer(upload_pb2_grpc.UploadServiceServicer):
    """gRPC servicer for Upload service."""

    async def InitiateUpload(
        self,
        request: upload_pb2.InitiateUploadRequest,
        context,
    ) -> upload_pb2.InitiateUploadResponse:
        """Initiate a chunked upload."""
        try:
            return await handle_initiate_upload(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def UploadChunk(
        self,
        request: upload_pb2.UploadChunkRequest,
        context,
    ) -> upload_pb2.UploadChunkResponse:
        """Get presigned URL for chunk upload."""
        try:
            return await handle_upload_chunk(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def CompleteUpload(
        self,
        request: upload_pb2.CompleteUploadRequest,
        context,
    ) -> upload_pb2.CompleteUploadResponse:
        """Complete the upload and start transcoding."""
        try:
            return await handle_complete_upload(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def AbortUpload(
        self,
        request: upload_pb2.AbortUploadRequest,
        context,
    ) -> upload_pb2.AbortUploadResponse:
        """Abort an upload."""
        try:
            return await handle_abort_upload(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise
