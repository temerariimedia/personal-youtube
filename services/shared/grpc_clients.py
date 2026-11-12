"""gRPC client factories for inter-service communication."""

import os
from typing import Optional

import grpc
from grpc import aio


class GRPCClients:
    """Factory for creating gRPC clients to other services."""

    def __init__(self):
        """Initialize client factory."""
        self._channels: dict[str, aio.Channel] = {}
        self._clients: dict[str, any] = {}

    def get_channel(self, service_name: str, port: int) -> aio.Channel:
        """Get or create a gRPC channel to a service.
        
        Args:
            service_name: Name of the service
            port: gRPC port number
            
        Returns:
            gRPC channel
        """
        key = f"{service_name}:{port}"
        
        if key not in self._channels:
            # Get service URL from environment or use localhost
            host = os.getenv(f"{service_name.upper().replace('-', '_')}_HOST", "localhost")
            address = f"{host}:{port}"
            
            self._channels[key] = aio.insecure_channel(address)
        
        return self._channels[key]

    def get_search_client(self):
        """Get Search service client."""
        from proto.generated import search_pb2_grpc  # type: ignore
        
        channel = self.get_channel("search-service", 50054)
        return search_pb2_grpc.SearchServiceStub(channel)

    def get_metadata_client(self):
        """Get Metadata service client."""
        from proto.generated import metadata_pb2_grpc  # type: ignore
        
        channel = self.get_channel("metadata-service", 50053)
        return metadata_pb2_grpc.MetadataServiceStub(channel)

    def get_transcode_client(self):
        """Get Transcode service client."""
        from proto.generated import transcode_pb2_grpc  # type: ignore
        
        channel = self.get_channel("transcode-service", 50052)
        return transcode_pb2_grpc.TranscodeServiceStub(channel)

    def get_upload_client(self):
        """Get Upload service client."""
        from proto.generated import upload_pb2_grpc  # type: ignore
        
        channel = self.get_channel("upload-service", 50051)
        return upload_pb2_grpc.UploadServiceStub(channel)

    async def close_all(self):
        """Close all channels."""
        for channel in self._channels.values():
            await channel.close()
        self._channels.clear()
        self._clients.clear()


# Global client factory instance
grpc_clients = GRPCClients()
