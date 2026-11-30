"""Server-Sent Events (SSE) streaming helpers."""

import json
import time
from typing import AsyncIterator, Dict, List

from app.services.error_handler import LLMAppError, sanitize_message
from app.services.llm_client import BaseLLMAdapter
from app.services.usage_tracker import UsageTracker


def format_sse_event(payload: Dict[str, object]) -> str:
    """Serialize a dictionary as an SSE data frame."""
    return f"data: {json.dumps(payload)}\n\n"


async def stream_chat_events(
    *,
    adapter: BaseLLMAdapter,
    tracker: UsageTracker,
    messages: List[Dict[str, str]],
    model: str,
    temperature: float,
    max_tokens: int,
    request_id: str,
) -> AsyncIterator[str]:
    """Stream incremental text chunks as SSE events and record usage on completion."""
    start_time = time.perf_counter()
    accumulated_text: List[str] = []
    input_text = "\n".join(m["content"] for m in messages)

    try:
        async for chunk in adapter.stream_chat_completion(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        ):
            if chunk.content:
                accumulated_text.append(chunk.content)
                yield format_sse_event(
                    {
                        "type": "chunk",
                        "content": chunk.content,
                        "request_id": request_id,
                    }
                )
            if chunk.done:
                duration_ms = (time.perf_counter() - start_time) * 1000.0
                usage_record = tracker.record_usage(
                    request_id=request_id,
                    model=model,
                    provider=adapter.provider_name,
                    endpoint="/api/v1/chat/stream",
                    duration_ms=duration_ms,
                    input_tokens=chunk.input_tokens,
                    output_tokens=chunk.output_tokens,
                    fallback_input_text=input_text,
                    fallback_output_text="".join(accumulated_text),
                )
                yield format_sse_event(
                    {
                        "type": "done",
                        "request_id": request_id,
                        "usage": usage_record.dict(),
                    }
                )
    except LLMAppError as exc:
        yield format_sse_event(
            {
                "type": "error",
                "error_code": exc.error_code,
                "message": exc.message,
                "status_code": exc.status_code,
                "retryable": exc.retryable,
                "request_id": request_id,
            }
        )
    except Exception as exc:
        yield format_sse_event(
            {
                "type": "error",
                "error_code": "stream_error",
                "message": sanitize_message(f"Streaming interrupted: {exc}"),
                "status_code": 500,
                "retryable": True,
                "request_id": request_id,
            }
        )
