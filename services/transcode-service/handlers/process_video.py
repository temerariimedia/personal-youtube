"""Process video handler - full transcoding pipeline."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from services.shared.grpc_clients import grpc_clients

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import transcode_pb2


async def handle_process_video(
    request: transcode_pb2.ProcessVideoRequest,
    context,
) -> transcode_pb2.ProcessVideoResponse:
    """Handle ProcessVideo RPC - full transcoding pipeline.
    
    Args:
        request: Process video request
        context: gRPC context
        
    Returns:
        Process video response
    """
    # Import backend transcoding logic
    from src.tasks.transcode import distributed_process_video, monolithic_process_video
    
    # Create a mock task instance for the transcoding functions
    class MockTask:
        def retry(self, exc, countdown):
            return exc
    
    task_instance = MockTask()
    
    # Process video using distributed or monolithic approach
    if request.use_distributed:
        result = distributed_process_video(
            task_instance,
            request.video_id,
            request.s3_key,
        )
    else:
        result = monolithic_process_video(
            task_instance,
            request.video_id,
            request.s3_key,
        )
    
    # Update video status via Metadata service
    try:
        metadata_client = grpc_clients.get_metadata_client()
        from proto.generated import metadata_pb2 as metadata_pb2_proto
        
        # Update video with transcoding results
        # Note: This is a simplified version - full implementation would update all fields
        pass  # TODO: Call Metadata.UpdateVideo with results
    except Exception as e:
        import logging
        logging.error(f"Failed to update video metadata: {e}")
    
    return transcode_pb2.ProcessVideoResponse(
        video_id=result["video_id"],
        status=result["status"],
        duration=result.get("duration", 0),
        qualities=result.get("qualities", []),
        manifest_key=result.get("manifest_key", ""),
        thumbnail_key=result.get("thumbnail_key", ""),
    )
