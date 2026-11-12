"""gRPC health check servicer."""

from grpc_health.v1 import health, health_pb2, health_pb2_grpc


class HealthServicer(health.HealthServicer):
    """gRPC health check servicer implementation."""

    def __init__(self):
        """Initialize health servicer."""
        super().__init__()
        self._services: dict[str, health_pb2.HealthCheckResponse.ServingStatus] = {}

    def set_service_health(
        self,
        service: str,
        status: health_pb2.HealthCheckResponse.ServingStatus,
    ):
        """Set health status for a service.
        
        Args:
            service: Service name
            status: Health status
        """
        self._services[service] = status

    async def Check(
        self,
        request: health_pb2.HealthCheckRequest,
        context,
    ) -> health_pb2.HealthCheckResponse:
        """Check health of a service.
        
        Args:
            request: Health check request
            context: gRPC context
            
        Returns:
            Health check response
        """
        service = request.service
        
        # Default to SERVING if service not explicitly set
        if service not in self._services:
            status = health_pb2.HealthCheckResponse.SERVING
        else:
            status = self._services[service]
        
        return health_pb2.HealthCheckResponse(status=status)


def add_health_servicer(server):
    """Add health check servicer to gRPC server.
    
    Args:
        server: gRPC server instance
    """
    health_servicer = HealthServicer()
    health_pb2_grpc.add_HealthServicer_to_server(health_servicer, server)
    return health_servicer
