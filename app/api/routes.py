"""FastAPI routes for all 7 LLM API LAB modules."""

import time
from typing import Dict, List

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from app.config import Settings, get_settings
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ErrorSimulateRequest,
    HealthResponse,
    StructuredChatRequest,
    StructuredChatResponse,
    UsageRecord,
    UsageSummary,
)
from app.services.error_handler import (
    ContextLengthExceededError,
    InsufficientCreditsError,
    InvalidCredentialsError,
    InvalidRequestError,
    MalformedStructuredOutputError,
    NetworkFailureError,
    ProviderError,
    RateLimitError,
    RequestTimeoutError,
    execute_with_retries,
    generate_request_id,
)
from app.services.llm_client import get_llm_adapter
from app.services.prompt_builder import SYSTEM_PROMPT_EXAMPLES, build_messages
from app.services.streaming import stream_chat_events
from app.services.structured_output import parse_and_validate_structured_output
from app.services.usage_tracker import usage_tracker

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["Module 1: Safe Model Call"])
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health and sanitized configuration (never exposes API keys)."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        provider_mode=settings.effective_provider(),
        model=settings.llm_model,
        base_url=settings.llm_base_url,
        api_key_configured=settings.api_key_configured(),
    )


@router.get("/api/v1/models", tags=["Module 1 & 2: Models & Prompts"])
async def list_models_and_presets(settings: Settings = Depends(get_settings)) -> Dict[str, object]:
    """Return active model info, configurable pricing status, and system prompt examples."""
    active_model = settings.llm_model
    pricing = settings.model_pricing.get(active_model)
    return {
        "active_provider": settings.effective_provider(),
        "active_model": active_model,
        "available_demo_models": [
            active_model,
            "mock-llm-v1",
            "gpt-4o-mini",
        ],
        "pricing_configured_for_active_model": pricing is not None,
        "active_model_pricing": pricing.dict() if pricing else None,
        "system_prompt_examples": SYSTEM_PROMPT_EXAMPLES,
        "limits": {
            "max_request_chars": settings.llm_max_request_chars,
            "max_history_turns": settings.llm_max_history_turns,
            "timeout_seconds": settings.llm_timeout_seconds,
            "max_retries": settings.llm_max_retries,
        },
    }


@router.post("/api/v1/chat", response_model=ChatResponse, tags=["Module 1 & 2: Chat"])
async def chat_completion(
    payload: ChatRequest,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    """Execute a safe, validated, retry-protected chat completion."""
    request_id = generate_request_id()
    response.headers["X-Request-ID"] = request_id
    model = payload.model or settings.llm_model

    messages = build_messages(
        system_prompt=payload.system_prompt,
        user_message=payload.message,
        history=payload.history,
        max_request_chars=settings.llm_max_request_chars,
        max_history_turns=settings.llm_max_history_turns,
    )

    adapter = get_llm_adapter(settings)
    start_time = time.perf_counter()

    result = await execute_with_retries(
        lambda: adapter.chat_completion(
            messages=messages,
            model=model,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        ),
        max_retries=settings.llm_max_retries,
    )

    duration_ms = (time.perf_counter() - start_time) * 1000.0
    input_text = "\n".join(m["content"] for m in messages)
    usage = usage_tracker.record_usage(
        request_id=request_id,
        model=result.model,
        provider=result.provider,
        endpoint="/api/v1/chat",
        duration_ms=duration_ms,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        fallback_input_text=input_text,
        fallback_output_text=result.content,
    )

    return ChatResponse(
        request_id=request_id,
        model=result.model,
        provider=result.provider,
        reply=result.content,
        usage=usage,
        messages_sent_count=len(messages),
    )


@router.post("/api/v1/chat/stream", tags=["Module 3: Streaming"])
async def chat_stream(
    payload: ChatRequest,
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Stream incremental tokens to the browser using Server-Sent Events (SSE)."""
    request_id = generate_request_id()
    model = payload.model or settings.llm_model

    messages = build_messages(
        system_prompt=payload.system_prompt,
        user_message=payload.message,
        history=payload.history,
        max_request_chars=settings.llm_max_request_chars,
        max_history_turns=settings.llm_max_history_turns,
    )

    adapter = get_llm_adapter(settings)
    event_generator = stream_chat_events(
        adapter=adapter,
        tracker=usage_tracker,
        messages=messages,
        model=model,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        request_id=request_id,
    )

    return StreamingResponse(
        event_generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Request-ID": request_id,
        },
    )


@router.post("/api/v1/chat/json", response_model=StructuredChatResponse, tags=["Module 4: Structured JSON"])
async def chat_structured_json(
    payload: StructuredChatRequest,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> StructuredChatResponse:
    """Request structured JSON from the LLM and strictly validate it via Pydantic."""
    request_id = generate_request_id()
    response.headers["X-Request-ID"] = request_id
    model = payload.model or settings.llm_model

    messages = build_messages(
        system_prompt=payload.system_prompt,
        user_message=payload.prompt,
        history=[],
        max_request_chars=settings.llm_max_request_chars,
        max_history_turns=settings.llm_max_history_turns,
    )

    adapter = get_llm_adapter(settings)
    start_time = time.perf_counter()

    result = await execute_with_retries(
        lambda: adapter.chat_completion(
            messages=messages,
            model=model,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
            json_mode=True,
            simulate_malformed=payload.simulate_malformed,
        ),
        max_retries=settings.llm_max_retries,
    )

    validated_data, parse_method = parse_and_validate_structured_output(result.content)
    duration_ms = (time.perf_counter() - start_time) * 1000.0
    input_text = "\n".join(m["content"] for m in messages)

    usage = usage_tracker.record_usage(
        request_id=request_id,
        model=result.model,
        provider=result.provider,
        endpoint="/api/v1/chat/json",
        duration_ms=duration_ms,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        fallback_input_text=input_text,
        fallback_output_text=result.content,
    )

    return StructuredChatResponse(
        request_id=request_id,
        model=result.model,
        provider=result.provider,
        validated=True,
        data=validated_data,
        parse_method=parse_method,
        usage=usage,
    )


@router.get("/api/v1/usage", response_model=List[UsageRecord], tags=["Module 6: Usage"])
async def get_usage_history(limit: int = 50) -> List[UsageRecord]:
    """Return recent token usage and cost estimate records."""
    safe_limit = max(1, min(limit, 200))
    return usage_tracker.list_records(limit=safe_limit)


@router.get("/api/v1/usage/summary", response_model=UsageSummary, tags=["Module 6: Usage"])
async def get_usage_summary() -> UsageSummary:
    """Return aggregated token counts and estimated costs."""
    return usage_tracker.get_summary()


@router.post("/api/v1/demo/error", tags=["Module 5: Error Simulator"])
async def simulate_controlled_error(payload: ErrorSimulateRequest) -> None:
    """
    Safely simulate controlled LLM API errors without touching real credentials
    or consuming real API credits.
    """
    err_type = payload.error_type
    if err_type == "invalid_credentials":
        raise InvalidCredentialsError(
            "Simulated 401: Invalid or expired API credentials (no real key affected)."
        )
    if err_type == "insufficient_credits":
        raise InsufficientCreditsError(
            "Simulated 402: Provider account has insufficient credits or quota."
        )
    if err_type == "rate_limit":
        raise RateLimitError(
            "Simulated 429: Rate limit exceeded. Respect Retry-After before retrying.",
            retry_after_seconds=payload.retry_after_seconds,
        )
    if err_type == "timeout":
        raise RequestTimeoutError(
            "Simulated 504: Upstream LLM request exceeded configured timeout."
        )
    if err_type == "network_failure":
        raise NetworkFailureError(
            "Simulated 503: Network connection to LLM provider failed."
        )
    if err_type == "invalid_request":
        raise InvalidRequestError(
            "Simulated 400: Request payload failed validation or exceeded limits."
        )
    if err_type == "context_length":
        raise ContextLengthExceededError(
            "Simulated 413: Prompt + history exceeded model context window."
        )
    if err_type == "provider_error":
        raise ProviderError(
            "Simulated 502: Upstream provider returned a 5xx server error."
        )
    if err_type == "malformed_json":
        raise MalformedStructuredOutputError(
            "Simulated 422: Model returned malformed JSON that failed Pydantic validation."
        )
