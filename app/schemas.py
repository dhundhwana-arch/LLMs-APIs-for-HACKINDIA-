"""Pydantic request and response schemas for LLM API LAB."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, validator


class HistoryMessage(BaseModel):
    """A single turn in conversation history (only user or assistant allowed)."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=8000)

    @validator("content")
    def content_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Message content cannot be blank.")
        return v.strip()


class ChatRequest(BaseModel):
    """Request body for standard and streaming chat completions."""

    message: str = Field(..., min_length=1, max_length=8000, description="Current user prompt.")
    system_prompt: str = Field(
        default="You are a helpful, concise technical AI assistant.",
        max_length=4000,
        description="System instruction kept separate from user input.",
    )
    history: List[HistoryMessage] = Field(
        default_factory=list,
        description="Previous conversation turns.",
    )
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=512, ge=1, le=4096)
    model: Optional[str] = Field(default=None, description="Optional model override.")

    @validator("message")
    def message_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("User message cannot be blank.")
        return v.strip()


class StructuredAnalysis(BaseModel):
    """Validated JSON schema required by Module 4."""

    summary: str = Field(..., min_length=1)
    key_points: List[str] = Field(..., min_items=1)
    confidence: float = Field(..., ge=0.0, le=1.0)
    next_steps: List[str] = Field(..., min_items=1)

    @validator("summary")
    def summary_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("summary must not be empty.")
        return v.strip()

    @validator("key_points", "next_steps")
    def list_items_not_blank(cls, items: List[str]) -> List[str]:
        cleaned = [item.strip() for item in items if item and item.strip()]
        if not cleaned:
            raise ValueError("List must contain at least one non-empty string.")
        return cleaned


class StructuredChatRequest(BaseModel):
    """Request body for structured JSON output endpoint."""

    prompt: str = Field(..., min_length=1, max_length=8000)
    system_prompt: str = Field(
        default=(
            "Analyze the user's input and respond ONLY with valid JSON matching "
            "the schema: summary, key_points, confidence (0.0-1.0), next_steps."
        ),
        max_length=4000,
    )
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=512, ge=1, le=4096)
    model: Optional[str] = None
    simulate_malformed: bool = Field(
        default=False,
        description="In mock mode, simulates malformed JSON to test validation rejection.",
    )

    @validator("prompt")
    def prompt_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Prompt cannot be blank.")
        return v.strip()


class UsageRecord(BaseModel):
    """Token usage and cost estimate record for a single request."""

    request_id: str
    model: str
    provider: str
    endpoint: str
    input_tokens: int = Field(..., ge=0)
    output_tokens: int = Field(..., ge=0)
    total_tokens: int = Field(..., ge=0)
    usage_source: Literal["provider", "estimated"]
    estimated_cost_usd: Optional[float] = None
    pricing_configured: bool = False
    cost_disclaimer: str = "Estimated cost is not a final billing amount."
    duration_ms: float = Field(..., ge=0.0)
    timestamp: str


class UsageSummary(BaseModel):
    """Aggregated token and cost statistics."""

    total_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    total_estimated_cost_usd: Optional[float] = None
    priced_requests: int
    unpriced_requests: int
    cost_disclaimer: str = "Estimated cost is not a final billing amount."


class ChatResponse(BaseModel):
    """Standard chat completion response."""

    request_id: str
    model: str
    provider: str
    reply: str
    usage: UsageRecord
    messages_sent_count: int


class StructuredChatResponse(BaseModel):
    """Validated structured JSON response."""

    request_id: str
    model: str
    provider: str
    validated: bool = True
    data: StructuredAnalysis
    parse_method: str
    usage: UsageRecord


class ErrorSimulateRequest(BaseModel):
    """Controlled error simulation request for Module 5."""

    error_type: Literal[
        "invalid_credentials",
        "insufficient_credits",
        "rate_limit",
        "timeout",
        "network_failure",
        "invalid_request",
        "context_length",
        "provider_error",
        "malformed_json",
    ]
    retry_after_seconds: Optional[int] = Field(default=2, ge=1, le=60)


class ErrorResponse(BaseModel):
    """Standard sanitized error response."""

    error_code: str
    message: str
    status_code: int
    retryable: bool
    request_id: str
    retry_after_seconds: Optional[int] = None
    details: Optional[Dict[str, Any]] = None


class HealthResponse(BaseModel):
    """Safe health check response without secrets."""

    status: str
    app_name: str
    version: str
    provider_mode: str
    model: str
    base_url: str
    api_key_configured: bool
