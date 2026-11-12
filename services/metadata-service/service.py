"""Metadata Service implementation."""

import sys
from pathlib import Path

# Add proto generated directory to path
sys.path.insert(0, str(Path(__file__).parent / "proto" / "generated"))

from services.shared.error_handling import handle_grpc_error
from services.metadata_service.handlers.get_video import handle_get_video
from services.metadata_service.handlers.list_videos import handle_list_videos
from services.metadata_service.handlers.update_video import handle_update_video
from services.metadata_service.handlers.delete_video import handle_delete_video

# Import generated proto code
try:
    from proto.generated import metadata_pb2, metadata_pb2_grpc
except ImportError:
    print("Error: Generated proto code not found. Run: python services/scripts/generate_protos.py")
    sys.exit(1)


class MetadataServiceServicer(metadata_pb2_grpc.MetadataServiceServicer):
    """gRPC servicer for Metadata service."""

    async def GetVideo(
        self,
        request: metadata_pb2.GetVideoRequest,
        context,
    ) -> metadata_pb2.GetVideoResponse:
        """Get video by ID."""
        try:
            return await handle_get_video(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def ListVideos(
        self,
        request: metadata_pb2.ListVideosRequest,
        context,
    ) -> metadata_pb2.ListVideosResponse:
        """List videos with pagination."""
        try:
            return await handle_list_videos(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def UpdateVideo(
        self,
        request: metadata_pb2.UpdateVideoRequest,
        context,
    ) -> metadata_pb2.UpdateVideoResponse:
        """Update video metadata and index in search."""
        try:
            return await handle_update_video(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def DeleteVideo(
        self,
        request: metadata_pb2.DeleteVideoRequest,
        context,
    ) -> metadata_pb2.DeleteVideoResponse:
        """Delete video and remove from search index."""
        try:
            return await handle_delete_video(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise
