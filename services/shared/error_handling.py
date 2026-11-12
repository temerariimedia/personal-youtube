"""gRPC error codes and exception mapping."""

from typing import Optional

import grpc


class GRPCError(Exception):
    """Base exception for gRPC errors."""

    def __init__(self, message: str, code: grpc.StatusCode, details: Optional[str] = None):
        """Initialize gRPC error.
        
        Args:
            message: Error message
            code: gRPC status code
            details: Additional error details
        """
        super().__init__(message)
        self.code = code
        self.details = details


def map_exception_to_grpc_status(exception: Exception) -> tuple[grpc.StatusCode, str]:
    """Map Python exception to gRPC status code.
    
    Args:
        exception: Python exception
        
    Returns:
        Tuple of (status_code, error_message)
    """
    if isinstance(exception, ValueError):
        return grpc.StatusCode.INVALID_ARGUMENT, str(exception)
    elif isinstance(exception, KeyError):
        return grpc.StatusCode.NOT_FOUND, f"Resource not found: {str(exception)}"
    elif isinstance(exception, PermissionError):
        return grpc.StatusCode.PERMISSION_DENIED, str(exception)
    elif isinstance(exception, TimeoutError):
        return grpc.StatusCode.DEADLINE_EXCEEDED, str(exception)
    elif isinstance(exception, ConnectionError):
        return grpc.StatusCode.UNAVAILABLE, f"Service unavailable: {str(exception)}"
    else:
        return grpc.StatusCode.INTERNAL, f"Internal error: {str(exception)}"


def handle_grpc_error(context: grpc.aio.ServicerContext, exception: Exception) -> None:
    """Handle exception in gRPC handler and set appropriate status.
    
    Args:
        context: gRPC servicer context
        exception: Exception to handle
    """
    code, message = map_exception_to_grpc_status(exception)
    context.set_code(code)
    context.set_details(message)
