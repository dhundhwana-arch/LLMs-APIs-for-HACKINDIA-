"""Structured error taxonomy, retry policy, and secret-safe error formatting."""

import asyncio
import re
from typing import Callable, Awaitable, Optional, TypeVar
from uuid import uuid4

T = TypeVar("T")

SECRET_PATTERN = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|Bearer\s+[A-Za-z0-9._\-]+)", re.IGNORECASE)


def generate_request_id() -> str:
    """Generate a short, traceable request ID for debugging."""
    return f"req_{uuid4().hex[:12]}"


def sanitize_message(text: str) -> str:
    """Redact potential API keys or Bearer tokens from error messages."""
    if not text:
        return "An unexpected error occurred."
    return SECRET_PATTERN.sub("[REDACTED]", str(text))


class LLMAppError(Exception):
    """Base application exception with HTTP mapping and retryability metadata."""

    status_code: int = 500
    error_code: str = "internal_error"
    retryable: bool = False

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        error_code: Optional[str] = None,
        retryable: Optional[bool] = None,
        retry_after_seconds: Optional[int] = None,
    ) -> None:
        super().__init__(sanitize_message(message))
        self.message = sanitize_message(message)
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        if retryable is not None:
            self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


class InvalidCredentialsError(LLMAppError):
    status_code = 401
    error_code = "invalid_credentials"
    retryable = False


class InsufficientCreditsError(LLMAppError):
    status_code = 402
    error_code = "insufficient_credits"
    retryable = False


class RateLimitError(LLMAppError):
    status_code = 429
    error_code = "rate_limit_exceeded"
    retryable = True


class RequestTimeoutError(LLMAppError):
    status_code = 504
    error_code = "request_timeout"
    retryable = True


class NetworkFailureError(LLMAppError):
    status_code = 503
    error_code = "network_failure"
    retryable = True


class InvalidRequestError(LLMAppError):
    status_code = 400
    error_code = "invalid_request"
    retryable = False


class ContextLengthExceededError(LLMAppError):
    status_code = 413
    error_code = "context_length_exceeded"
    retryable = False


class ProviderError(LLMAppError):
    status_code = 502
    error_code = "provider_error"
    retryable = True


class MalformedStructuredOutputError(LLMAppError):
    status_code = 422
    error_code = "malformed_structured_output"
    retryable = False


def map_http_status_to_error(
    status_code: int,
    provider_message: str = "",
    retry_after: Optional[str] = None,
) -> LLMAppError:
    """Map an upstream HTTP status code to a safe, user-friendly LLMAppError."""
    lowered = (provider_message or "").lower()
    retry_after_int: Optional[int] = None
    if retry_after and retry_after.isdigit():
        retry_after_int = int(retry_after)

    if status_code in (401, 403):
        return InvalidCredentialsError(
            "Authentication with the LLM provider failed. Check your server-side API key configuration."
        )
    if status_code == 402 or "insufficient_quota" in lowered or "credit" in lowered:
        return InsufficientCreditsError(
            "The LLM provider account has insufficient credits or quota remaining."
        )
    if status_code == 429:
        return RateLimitError(
            "Rate limit reached on the LLM provider. Please wait and retry.",
            retry_after_seconds=retry_after_int,
        )
    if status_code == 413 or "context_length" in lowered or "maximum context" in lowered:
        return ContextLengthExceededError(
            "The prompt and conversation history exceed the model's context length limit."
        )
    if status_code == 400:
        return InvalidRequestError(
            "The request was rejected by the LLM provider as invalid. Check parameters and input size."
        )
    if status_code in (500, 502, 503, 504):
        return ProviderError(
            f"The upstream LLM provider returned a temporary server error (HTTP {status_code})."
        )
    return ProviderError(
        f"The upstream LLM provider returned an unexpected error (HTTP {status_code}).",
        retryable=False,
    )


async def execute_with_retries(
    operation: Callable[[], Awaitable[T]],
    *,
    max_retries: int = 2,
    base_delay_seconds: float = 0.25,
    max_retry_after_seconds: float = 2.0,
) -> T:
    """Execute an async operation with bounded retries for retryable errors only."""
    attempt = 0
    while True:
        try:
            return await operation()
        except LLMAppError as exc:
            if not exc.retryable or attempt >= max_retries:
                raise
            delay = base_delay_seconds * (2 ** attempt)
            if exc.retry_after_seconds is not None:
                delay = min(float(exc.retry_after_seconds), max_retry_after_seconds)
            attempt += 1
            await asyncio.sleep(delay)
