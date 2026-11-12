"""gRPC interceptors for logging and tracing."""

import logging
import time
import uuid
from typing import Callable

import grpc
from grpc import aio


class LoggingInterceptor(aio.ServerInterceptor):
    """Interceptor for logging gRPC requests."""

    def __init__(self, logger: logging.Logger):
        """Initialize logging interceptor.
        
        Args:
            logger: Logger instance
        """
        self.logger = logger

    async def intercept_service(
        self,
        continuation: Callable,
        handler_call_details: aio.HandlerCallDetails,
    ):
        """Intercept service calls for logging.
        
        Args:
            continuation: Continuation function
            handler_call_details: Handler call details
        """
        method = handler_call_details.method
        start_time = time.time()
        correlation_id = str(uuid.uuid4())

        self.logger.info(
            "gRPC request started",
            extra={
                "correlation_id": correlation_id,
                "method": method,
                "service": handler_call_details.service,
            },
        )

        try:
            response = await continuation(handler_call_details)
            duration = time.time() - start_time

            self.logger.info(
                "gRPC request completed",
                extra={
                    "correlation_id": correlation_id,
                    "method": method,
                    "duration_ms": duration * 1000,
                    "status": "success",
                },
            )

            return response
        except Exception as e:
            duration = time.time() - start_time

            self.logger.error(
                "gRPC request failed",
                extra={
                    "correlation_id": correlation_id,
                    "method": method,
                    "duration_ms": duration * 1000,
                    "status": "error",
                    "error": str(e),
                },
                exc_info=True,
            )

            raise


class TracingInterceptor(aio.ServerInterceptor):
    """Interceptor for distributed tracing (placeholder for OpenTelemetry)."""

    def __init__(self):
        """Initialize tracing interceptor."""
        pass

    async def intercept_service(
        self,
        continuation: Callable,
        handler_call_details: aio.HandlerCallDetails,
    ):
        """Intercept service calls for tracing.
        
        Args:
            continuation: Continuation function
            handler_call_details: Handler call details
        """
        # TODO: Integrate with OpenTelemetry when available
        return await continuation(handler_call_details)
