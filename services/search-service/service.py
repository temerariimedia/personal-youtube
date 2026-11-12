"""Search Service implementation."""

import sys
from pathlib import Path

# Add proto generated directory to path
sys.path.insert(0, str(Path(__file__).parent / "proto" / "generated"))

from services.shared.error_handling import handle_grpc_error
from services.search_service.handlers.search import handle_search
from services.search_service.handlers.index import handle_index_video
from services.search_service.handlers.delete import handle_delete_video

# Import generated proto code
try:
    from proto.generated import search_pb2, search_pb2_grpc
except ImportError:
    print("Error: Generated proto code not found. Run: python services/scripts/generate_protos.py")
    sys.exit(1)


class SearchServiceServicer(search_pb2_grpc.SearchServiceServicer):
    """gRPC servicer for Search service."""

    async def Search(
        self,
        request: search_pb2.SearchRequest,
        context,
    ) -> search_pb2.SearchResponse:
        """Search videos using hybrid search (keyword + vector)."""
        try:
            return await handle_search(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def IndexVideo(
        self,
        request: search_pb2.IndexVideoRequest,
        context,
    ) -> search_pb2.IndexVideoResponse:
        """Index a video in Elasticsearch."""
        try:
            return await handle_index_video(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise

    async def DeleteVideo(
        self,
        request: search_pb2.DeleteVideoRequest,
        context,
    ) -> search_pb2.DeleteVideoResponse:
        """Delete a video from Elasticsearch index."""
        try:
            return await handle_delete_video(request, context)
        except Exception as e:
            handle_grpc_error(context, e)
            raise
