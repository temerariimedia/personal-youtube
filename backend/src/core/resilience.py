"""Resilience patterns: circuit breakers, retries, and timeouts."""

import asyncio
import time
from enum import Enum
from typing import Any, Callable, TypeVar

from src.core.metrics import circuit_breaker_state

T = TypeVar("T")


class CircuitState(str, Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """Circuit breaker pattern for fault tolerance."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: type[Exception] = Exception,
    ):
        """Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before attempting recovery
            expected_exception: Exception type to catch
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: float | None = None
        self.success_count = 0

    async def call(
        self,
        func: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """Call function with circuit breaker protection.

        Args:
            func: Function to call
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            CircuitOpenError: If circuit is open
            Exception: Original exception from function
        """
        # Check circuit state
        if self.state == CircuitState.OPEN:
            if self._should_attempt_recovery():
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0
            else:
                raise CircuitOpenError("Circuit breaker is OPEN")

        # Attempt call
        try:
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)

            # Success - reset failure count
            self._on_success()
            return result

        except self.expected_exception as e:
            self._on_failure()
            raise

    def _on_success(self) -> None:
        """Handle successful call."""
        self.failure_count = 0

        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            # Require 2 successes to close circuit
            if self.success_count >= 2:
                self.state = CircuitState.CLOSED
                self.success_count = 0
        
        # Update metrics
        self._update_metrics()

    def _on_failure(self) -> None:
        """Handle failed call."""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
        
        # Update metrics
        self._update_metrics()
    
    def _update_metrics(self) -> None:
        """Update Prometheus metrics for circuit breaker state."""
        service_name = getattr(self, "service_name", "unknown")
        state_value = {
            CircuitState.CLOSED: 0,
            CircuitState.OPEN: 1,
            CircuitState.HALF_OPEN: 2,
        }.get(self.state, 0)
        circuit_breaker_state.labels(service=service_name).set(state_value)

    def _should_attempt_recovery(self) -> bool:
        """Check if enough time has passed to attempt recovery."""
        if self.last_failure_time is None:
            return True

        elapsed = time.time() - self.last_failure_time
        return elapsed >= self.recovery_timeout


class CircuitOpenError(Exception):
    """Raised when circuit breaker is open."""

    pass


async def retry_with_backoff(
    func: Callable[..., Any],
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """Retry function with exponential backoff.

    Args:
        func: Function to retry
        max_retries: Maximum number of retries
        initial_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        exponential_base: Base for exponential backoff
        *args: Function arguments
        **kwargs: Function keyword arguments

    Returns:
        Function result

    Raises:
        Exception: Last exception if all retries fail
    """
    last_exception = None
    delay = initial_delay

    for attempt in range(max_retries + 1):
        try:
            if asyncio.iscoroutinefunction(func):
                return await func(*args, **kwargs)
            else:
                return func(*args, **kwargs)
        except Exception as e:
            last_exception = e

            if attempt < max_retries:
                await asyncio.sleep(min(delay, max_delay))
                delay *= exponential_base
            else:
                raise last_exception

    raise last_exception


async def with_timeout(
    func: Callable[..., Any],
    timeout: float,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """Execute function with timeout.

    Args:
        func: Function to execute
        timeout: Timeout in seconds
        *args: Function arguments
        **kwargs: Function keyword arguments

    Returns:
        Function result

    Raises:
        asyncio.TimeoutError: If function exceeds timeout
    """
    if asyncio.iscoroutinefunction(func):
        return await asyncio.wait_for(func(*args, **kwargs), timeout=timeout)
    else:
        # For sync functions, run in executor
        loop = asyncio.get_event_loop()
        return await asyncio.wait_for(
            loop.run_in_executor(None, lambda: func(*args, **kwargs)),
            timeout=timeout,
        )


# Circuit breakers for different services
database_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=30,
)
database_circuit_breaker.service_name = "database"

redis_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=30,
)
redis_circuit_breaker.service_name = "redis"

elasticsearch_circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=60,
)
elasticsearch_circuit_breaker.service_name = "elasticsearch"
