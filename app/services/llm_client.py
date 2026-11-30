"""Provider-independent LLM adapter with OpenAI-compatible and Mock implementations."""

import asyncio
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator, Dict, List, Optional

import httpx

from app.config import Settings
from app.services.error_handler import (
    NetworkFailureError,
    ProviderError,
    RequestTimeoutError,
    map_http_status_to_error,
)
from app.services.usage_tracker import estimate_tokens_from_text


@dataclass
class LLMCompletionResult:
    """Normalized non-streaming LLM response."""

    content: str
    model: str
    provider: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


@dataclass
class LLMStreamChunk:
    """Normalized streaming chunk."""

    content: str = ""
    done: bool = False
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


class BaseLLMAdapter(ABC):
    """Abstract adapter interface keeping provider specifics isolated."""

    provider_name: str = "base"

    @abstractmethod
    async def chat_completion(
        self,
        *,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
        simulate_malformed: bool = False,
    ) -> LLMCompletionResult:
        """Execute a non-streaming chat completion."""

    @abstractmethod
    async def stream_chat_completion(
        self,
        *,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Yield incremental text chunks followed by a final done chunk."""


class MockLLMAdapter(BaseLLMAdapter):
    """Zero-cost local mock adapter for testing and offline HackIndia demos."""

    provider_name = "mock"

    def _build_contextual_reply(self, messages: List[Dict[str, str]], temperature: float) -> str:
        system_msg = next((m["content"] for m in messages if m["role"] == "system"), "")
        user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        history_count = sum(1 for m in messages if m["role"] in ("user", "assistant")) - 1

        sys_lower = system_msg.lower()
        if "3 concise bullet" in sys_lower or "bullet" in sys_lower:
            return (
                f"- Core topic: {user_msg[:80]}\n"
                f"- Context turns included: {history_count}\n"
                f"- Temperature setting: {temperature:.2f} (Mock LLM response)"
            )
        if "socratic" in sys_lower:
            return (
                f"Great question about '{user_msg[:70]}'. In a production LLM integration, "
                "we separate system instructions from user input and validate every payload.\n\n"
                "Guiding question: How would you handle a 429 rate-limit response without losing user state?"
            )
        return (
            f"[Mock LLM Response | turns={history_count + 1} | temp={temperature:.2f}]\n"
            f"Received prompt: \"{user_msg[:120]}\".\n"
            "This response was generated locally by MockLLMAdapter with no external API key or cost."
        )

    async def chat_completion(
        self,
        *,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
        simulate_malformed: bool = False,
    ) -> LLMCompletionResult:
        await asyncio.sleep(0.03)
        user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        input_text = "\n".join(m["content"] for m in messages)

        if json_mode:
            if simulate_malformed:
                reply = '{"summary": "Broken JSON", "key_points": "not-a-list", "confidence": 4.5'
            else:
                payload = {
                    "summary": f"Structured analysis for: {user_msg[:90]}",
                    "key_points": [
                        "Input validated by Pydantic before calling the LLM adapter.",
                        "System instructions isolated from user-controlled prompt content.",
                        "Mock provider returned schema-compliant JSON for safe verification.",
                    ],
                    "confidence": 0.91,
                    "next_steps": [
                        "Inspect validated JSON fields in the application.",
                        "Configure LLM_PROVIDER=openai_compatible and LLM_API_KEY to test a live endpoint.",
                    ],
                }
                reply = json.dumps(payload, indent=2)
        else:
            reply = self._build_contextual_reply(messages, temperature)

        return LLMCompletionResult(
            content=reply,
            model=model,
            provider=self.provider_name,
            input_tokens=estimate_tokens_from_text(input_text),
            output_tokens=estimate_tokens_from_text(reply),
        )

    async def stream_chat_completion(
        self,
        *,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> AsyncIterator[LLMStreamChunk]:
        reply = self._build_contextual_reply(messages, temperature)
        input_text = "\n".join(m["content"] for m in messages)
        words = reply.split(" ")

        for idx, word in enumerate(words):
            token = word if idx == 0 else f" {word}"
            await asyncio.sleep(0.03)
            yield LLMStreamChunk(content=token, done=False)

        yield LLMStreamChunk(
            content="",
            done=True,
            input_tokens=estimate_tokens_from_text(input_text),
            output_tokens=estimate_tokens_from_text(reply),
        )


class OpenAICompatibleAdapter(BaseLLMAdapter):
    """Adapter for any OpenAI-compatible /v1/chat/completions endpoint."""

    provider_name = "openai_compatible"

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key or ""
        self.timeout = httpx.Timeout(
            timeout=settings.llm_timeout_seconds,
            connect=settings.llm_connect_timeout_seconds,
        )

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def chat_completion(
        self,
        *,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
        simulate_malformed: bool = False,
    ) -> LLMCompletionResult:
        url = f"{self.base_url}/chat/completions"
        payload: Dict[str, object] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=self._headers(), json=payload)
        except httpx.TimeoutException as exc:
            raise RequestTimeoutError("Request to the LLM provider timed out.") from exc
        except httpx.RequestError as exc:
            raise NetworkFailureError("Network error while connecting to the LLM provider.") from exc

        if response.status_code >= 400:
            raise map_http_status_to_error(
                response.status_code,
                response.text,
                response.headers.get("Retry-After"),
            )

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError("LLM provider returned an empty choices list.", retryable=False)

        content = choices[0].get("message", {}).get("content", "")
        usage = data.get("usage") or {}
        return LLMCompletionResult(
            content=content,
            model=data.get("model", model),
            provider=self.provider_name,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )

    async def stream_chat_completion(
        self,
        *,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> AsyncIterator[LLMStreamChunk]:
        url = f"{self.base_url}/chat/completions"
        payload: Dict[str, object] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream("POST", url, headers=self._headers(), json=payload) as response:
                    if response.status_code >= 400:
                        body = await response.aread()
                        raise map_http_status_to_error(
                            response.status_code,
                            body.decode("utf-8", errors="ignore"),
                            response.headers.get("Retry-After"),
                        )

                    input_tokens: Optional[int] = None
                    output_tokens: Optional[int] = None

                    async for line in response.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        raw_data = line[len("data:"):].strip()
                        if raw_data == "[DONE]":
                            break
                        try:
                            chunk_json = json.loads(raw_data)
                        except json.JSONDecodeError:
                            continue

                        usage = chunk_json.get("usage")
                        if isinstance(usage, dict):
                            input_tokens = usage.get("prompt_tokens", input_tokens)
                            output_tokens = usage.get("completion_tokens", output_tokens)

                        choices = chunk_json.get("choices") or []
                        if choices:
                            delta = choices[0].get("delta") or {}
                            piece = delta.get("content")
                            if piece:
                                yield LLMStreamChunk(content=piece, done=False)

                    yield LLMStreamChunk(
                        content="",
                        done=True,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                    )
        except httpx.TimeoutException as exc:
            raise RequestTimeoutError("Streaming connection to the LLM provider timed out.") from exc
        except httpx.RequestError as exc:
            raise NetworkFailureError("Network interruption during streaming from LLM provider.") from exc


def get_llm_adapter(settings: Settings) -> BaseLLMAdapter:
    """Return the configured LLM adapter without exposing credentials."""
    if settings.effective_provider() == "openai_compatible":
        return OpenAICompatibleAdapter(settings)
    return MockLLMAdapter()
