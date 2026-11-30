"""Application configuration loaded safely from environment variables."""

import json
import os
from functools import lru_cache
from typing import Dict, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class ModelPricing(BaseModel):
    """Per-1M token pricing configuration for a model (USD)."""

    input_per_1m_usd: float = Field(..., ge=0.0)
    output_per_1m_usd: float = Field(..., ge=0.0)


def _parse_pricing_env(raw: str) -> Dict[str, ModelPricing]:
    """Parse configurable JSON pricing map from environment variable."""
    if not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
        result: Dict[str, ModelPricing] = {}
        if isinstance(parsed, dict):
            for model_name, rates in parsed.items():
                if isinstance(rates, dict):
                    result[str(model_name)] = ModelPricing(
                        input_per_1m_usd=float(rates.get("input_per_1m_usd", 0.0)),
                        output_per_1m_usd=float(rates.get("output_per_1m_usd", 0.0)),
                    )
        return result
    except (ValueError, TypeError):
        return {}


class Settings(BaseModel):
    """Runtime settings for LLM API LAB."""

    app_name: str = "LLM API LAB"
    app_version: str = "1.0.0"
    developer_name: str = "Divyesh Bambhaniya"

    # Provider settings
    llm_provider: str = Field(default_factory=lambda: os.getenv("LLM_PROVIDER", "mock").strip().lower())
    llm_api_key: Optional[str] = Field(default_factory=lambda: os.getenv("LLM_API_KEY") or None)
    llm_base_url: str = Field(
        default_factory=lambda: os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    )
    llm_model: str = Field(default_factory=lambda: os.getenv("LLM_MODEL", "mock-llm-v1"))

    # Safety, timeouts & limits
    llm_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LLM_TIMEOUT_SECONDS", "30.0"))
    )
    llm_connect_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LLM_CONNECT_TIMEOUT_SECONDS", "5.0"))
    )
    llm_max_retries: int = Field(
        default_factory=lambda: int(os.getenv("LLM_MAX_RETRIES", "2"))
    )
    llm_max_request_chars: int = Field(
        default_factory=lambda: int(os.getenv("LLM_MAX_REQUEST_CHARS", "8000"))
    )
    llm_max_history_turns: int = Field(
        default_factory=lambda: int(os.getenv("LLM_MAX_HISTORY_TURNS", "10"))
    )

    # Configurable per-model pricing (empty by default unless configured)
    model_pricing: Dict[str, ModelPricing] = Field(
        default_factory=lambda: _parse_pricing_env(os.getenv("LLM_MODEL_PRICING_JSON", ""))
    )

    def effective_provider(self) -> str:
        """Return active provider mode; falls back to mock if openai_compatible has no key."""
        if self.llm_provider == "openai_compatible" and self.llm_api_key:
            return "openai_compatible"
        return "mock"

    def api_key_configured(self) -> bool:
        """Return whether a non-empty API key is present without exposing it."""
        return bool(self.llm_api_key and self.llm_api_key.strip())


@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance."""
    return Settings()
