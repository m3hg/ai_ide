"""Retry utilities with exponential backoff for network operations."""

from __future__ import annotations

import time
import logging
from functools import wraps
from typing import Any, Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryError(Exception):
    """Raised when all retry attempts are exhausted."""

    def __init__(self, message: str, last_exception: Exception | None = None) -> None:
        super().__init__(message)
        self.last_exception = last_exception


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exponential_base: float = 2.0,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator implementing exponential backoff retry logic.

    Args:
        max_retries: Maximum number of retry attempts.
        base_delay: Initial delay in seconds between retries.
        max_delay: Maximum delay cap in seconds.
        exponential_base: Base for exponential calculation.
        retryable_exceptions: Tuple of exception types that trigger retries.
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception: Exception | None = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except retryable_exceptions as exc:
                    last_exception = exc
                    if attempt == max_retries:
                        logger.error(
                            "Function %s failed after %d retries: %s",
                            func.__name__,
                            max_retries,
                            exc,
                        )
                        raise RetryError(
                            f"{func.__name__} failed after {max_retries} retries",
                            last_exception=exc,
                        ) from exc
                    delay = min(
                        base_delay * (exponential_base ** attempt) + (0.1 * attempt),
                        max_delay,
                    )
                    logger.warning(
                        "Function %s attempt %d failed, retrying in %.1fs: %s",
                        func.__name__,
                        attempt + 1,
                        delay,
                        exc,
                    )
                    time.sleep(delay)
            raise RetryError("Unexpected retry loop exit", last_exception)

        return wrapper

    return decorator


async def async_retry_with_backoff(
    func: Callable[..., T],
    *args: Any,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exponential_base: float = 2.0,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
    **kwargs: Any,
) -> T:
    """Async version of retry with exponential backoff.

    Args:
        func: Async callable to retry.
        *args: Positional arguments for func.
        max_retries: Maximum number of retry attempts.
        base_delay: Initial delay in seconds.
        max_delay: Maximum delay cap in seconds.
        exponential_base: Base for exponential calculation.
        retryable_exceptions: Exception types that trigger retries.
        **kwargs: Keyword arguments for func.

    Returns:
        Result from successful func call.

    Raises:
        RetryError: When all retries are exhausted.
    """
    import asyncio

    last_exception: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return await func(*args, **kwargs)
        except retryable_exceptions as exc:
            last_exception = exc
            if attempt == max_retries:
                logger.error(
                    "Async function %s failed after %d retries: %s",
                    func.__name__,
                    max_retries,
                    exc,
                )
                raise RetryError(
                    f"{func.__name__} failed after {max_retries} retries",
                    last_exception=exc,
                ) from exc
            delay = min(
                base_delay * (exponential_base ** attempt) + (0.1 * attempt),
                max_delay,
            )
            logger.warning(
                "Async function %s attempt %d failed, retrying in %.1fs: %s",
                func.__name__,
                attempt + 1,
                delay,
                exc,
            )
            await asyncio.sleep(delay)
    raise RetryError("Unexpected async retry loop exit", last_exception)
