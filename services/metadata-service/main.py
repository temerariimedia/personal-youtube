"""Metadata Service - gRPC service for video metadata operations."""

import asyncio
import logging
import sys
from pathlib import Path
from concurrent import futures

import grpc
from grpc import aio

# Add proto generated directory to path
sys.path.insert(0, str(Path(__file__).parent / "proto" / "generated"))

from services.shared.config import settings
from services.shared.health import add_health_servicer
from services.shared.interceptors import LoggingInterceptor
from services.metadata_service.service import MetadataServiceServicer

# Import generated proto code
try:
    from proto.generated import metadata_pb2_grpc
except ImportError:
    print("Error: Generated proto code not found. Run: python services/scripts/generate_protos.py")
    sys.exit(1)


# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def serve():
    """Start the gRPC server."""
    server = aio.server(
        futures.ThreadPoolExecutor(max_workers=10),
        interceptors=[
            LoggingInterceptor(logger),
        ],
    )

    # Add Metadata service
    metadata_pb2_grpc.add_MetadataServiceServicer_to_server(
        MetadataServiceServicer(), server
    )

    # Add health check service
    health_servicer = add_health_servicer(server)
    health_servicer.set_service_health("metadata.MetadataService", 1)  # SERVING

    # Listen on port
    listen_addr = f"[::]:{settings.service_port}"
    server.add_insecure_port(listen_addr)

    logger.info(f"Metadata Service starting on {listen_addr}")
    await server.start()
    logger.info("Metadata Service started")

    # Wait for termination
    try:
        await server.wait_for_termination()
    except KeyboardInterrupt:
        logger.info("Shutting down Metadata Service")
        await server.stop(5)


if __name__ == "__main__":
    asyncio.run(serve())
