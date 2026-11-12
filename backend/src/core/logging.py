"""Structured logging with correlation IDs and JSON formatting."""

import contextvars
import logging
import sys
import uuid
from typing import Any

import structlog

# Correlation ID context variable
correlation_id: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id", default=""
)


def get_correlation_id() -> str:
    """Get current correlation ID or generate a new one."""
    corr_id = correlation_id.get()
    if not corr_id:
        corr_id = str(uuid.uuid4())
        correlation_id.set(corr_id)
    return corr_id


def set_correlation_id(corr_id: str) -> None:
    """Set correlation ID in context."""
    correlation_id.set(corr_id)


def configure_logging(log_level: str = "INFO", log_format: str = "json", service_name: str = "pvsp-api") -> None:
    """Configure structured logging.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_format: Output format (json or console)
        service_name: Service name for log entries
    """
    # Configure structlog
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    
    if log_format == "json":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())
    
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper()),
    )
    
    # Add service name and correlation ID to all logs
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(service=service_name)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance.
    
    Args:
        name: Logger name (typically __name__)
        
    Returns:
        Structured logger
    """
    logger = structlog.get_logger(name)
    corr_id = get_correlation_id()
    return logger.bind(correlation_id=corr_id)


class CorrelationIDMiddleware:
    """FastAPI middleware to extract and set correlation ID from headers."""
    
    def __init__(self, app):
        """Initialize middleware."""
        self.app = app
    
    async def __call__(self, scope, receive, send):
        """Process request and set correlation ID."""
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            
            # Extract correlation ID from header or generate new one
            corr_id_bytes = headers.get(b"x-correlation-id", b"")
            if corr_id_bytes:
                corr_id = corr_id_bytes.decode("utf-8")
            else:
                corr_id = str(uuid.uuid4())
            
            set_correlation_id(corr_id)
            structlog.contextvars.bind_contextvars(correlation_id=corr_id)
        
        await self.app(scope, receive, send)
