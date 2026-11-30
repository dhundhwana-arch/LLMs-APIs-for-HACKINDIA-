"""Tests for Module 5: Error handling, retries, timeouts, and secret redaction."""

import asyncio
from fastapi.testclient import TestClient

from app.main import app
from app.services.error_handler import (
    InvalidCredentialsError,
    RateLimitError,
    RequestTimeoutError,
    execute_with_retries,
    sanitize_message,
)


def test_error_simulator_scenarios():
    client = TestClient(app)

    r401 = client.post("/api/v1/demo/error", json={"error_type": "invalid_credentials"})
    assert r401.status_code == 401
    assert r401.json()["retryable"] is False
    assert "request_id" in r401.json()

    r429 = client.post(
        "/api/v1/demo/error",
        json={"error_type": "rate_limit", "retry_after_seconds": 3},
    )
    assert r429.status_code == 429
    assert r429.json()["retryable"] is True
    assert r429.headers.get("Retry-After") == "3"

    r504 = client.post("/api/v1/demo/error", json={"error_type": "timeout"})
    assert r504.status_code == 504
    assert r504.json()["retryable"] is True


def test_bounded_retries_retry_transient_errors_and_succeed():
    attempts = {"count": 0}

    async def flaky_call():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RateLimitError("Rate limited", retry_after_seconds=0)
        return "ok"

    result = asyncio.run(
        execute_with_retries(flaky_call, max_retries=2, base_delay_seconds=0.01)
    )
    assert result == "ok"
    assert attempts["count"] == 3


def test_non_retryable_errors_are_not_retried():
    attempts = {"count": 0}

    async def auth_fail():
        attempts["count"] += 1
        raise InvalidCredentialsError("Bad key")

    try:
        asyncio.run(
            execute_with_retries(auth_fail, max_retries=3, base_delay_seconds=0.01)
        )
        assert False, "Expected InvalidCredentialsError"
    except InvalidCredentialsError:
        assert attempts["count"] == 1


def test_timeout_exhausts_bounded_retries():
    attempts = {"count": 0}

    async def always_timeout():
        attempts["count"] += 1
        raise RequestTimeoutError("Timed out")

    try:
        asyncio.run(
            execute_with_retries(always_timeout, max_retries=2, base_delay_seconds=0.01)
        )
        assert False, "Expected RequestTimeoutError"
    except RequestTimeoutError:
        assert attempts["count"] == 3


def test_sanitize_message_redacts_api_keys():
    raw = "Failed with Bearer sk-secret1234567890abcdef and sk-anotherkey987654"
    cleaned = sanitize_message(raw)
    assert "sk-secret1234567890abcdef" not in cleaned
    assert "sk-anotherkey987654" not in cleaned
    assert "[REDACTED]" in cleaned
