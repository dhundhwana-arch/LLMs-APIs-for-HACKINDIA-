"""Token usage and configurable cost estimation tracker."""

from datetime import datetime, timezone
from threading import Lock
from typing import Dict, List, Optional

from app.config import ModelPricing
from app.schemas import UsageRecord, UsageSummary


def estimate_tokens_from_text(text: str) -> int:
    """Estimate token count (~4 characters per token) when provider usage is absent."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


class UsageTracker:
    """Thread-safe in-memory tracker for LLM token usage and cost estimates."""

    def __init__(self, pricing_table: Optional[Dict[str, ModelPricing]] = None) -> None:
        self._lock = Lock()
        self._records: List[UsageRecord] = []
        self._pricing_table: Dict[str, ModelPricing] = pricing_table or {}

    def set_pricing_table(self, pricing_table: Dict[str, ModelPricing]) -> None:
        """Update the configurable model pricing table."""
        with self._lock:
            self._pricing_table = pricing_table

    def calculate_cost(
        self, model: str, input_tokens: int, output_tokens: int
    ) -> tuple[Optional[float], bool]:
        """Compute estimated USD cost only if pricing is explicitly configured for the model."""
        pricing = self._pricing_table.get(model)
        if pricing is None:
            return None, False
        input_cost = (input_tokens / 1_000_000.0) * pricing.input_per_1m_usd
        output_cost = (output_tokens / 1_000_000.0) * pricing.output_per_1m_usd
        return round(input_cost + output_cost, 8), True

    def record_usage(
        self,
        *,
        request_id: str,
        model: str,
        provider: str,
        endpoint: str,
        duration_ms: float,
        input_tokens: Optional[int] = None,
        output_tokens: Optional[int] = None,
        fallback_input_text: str = "",
        fallback_output_text: str = "",
    ) -> UsageRecord:
        """Record usage preferring provider counts and clearly labeling estimates."""
        if input_tokens is not None and output_tokens is not None:
            used_source = "provider"
            final_in = max(0, int(input_tokens))
            final_out = max(0, int(output_tokens))
        else:
            used_source = "estimated"
            final_in = estimate_tokens_from_text(fallback_input_text)
            final_out = estimate_tokens_from_text(fallback_output_text)

        total_tokens = final_in + final_out
        estimated_cost, pricing_configured = self.calculate_cost(model, final_in, final_out)

        record = UsageRecord(
            request_id=request_id,
            model=model,
            provider=provider,
            endpoint=endpoint,
            input_tokens=final_in,
            output_tokens=final_out,
            total_tokens=total_tokens,
            usage_source=used_source,
            estimated_cost_usd=estimated_cost,
            pricing_configured=pricing_configured,
            cost_disclaimer="Estimated cost is not a final billing amount.",
            duration_ms=round(duration_ms, 2),
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        with self._lock:
            self._records.append(record)
        return record

    def list_records(self, limit: int = 50) -> List[UsageRecord]:
        """Return recent usage records, newest first."""
        with self._lock:
            return list(reversed(self._records[-limit:]))

    def get_summary(self) -> UsageSummary:
        """Return aggregated token and cost metrics."""
        with self._lock:
            total_requests = len(self._records)
            total_in = sum(r.input_tokens for r in self._records)
            total_out = sum(r.output_tokens for r in self._records)
            total_tokens = sum(r.total_tokens for r in self._records)
            priced = [r.estimated_cost_usd for r in self._records if r.estimated_cost_usd is not None]
            unpriced_count = total_requests - len(priced)
            total_cost: Optional[float] = round(sum(priced), 8) if priced else None

        return UsageSummary(
            total_requests=total_requests,
            total_input_tokens=total_in,
            total_output_tokens=total_out,
            total_tokens=total_tokens,
            total_estimated_cost_usd=total_cost,
            priced_requests=len(priced),
            unpriced_requests=unpriced_count,
            cost_disclaimer="Estimated cost is not a final billing amount.",
        )

    def clear(self) -> None:
        """Reset recorded usage (useful for tests)."""
        with self._lock:
            self._records.clear()


usage_tracker = UsageTracker()
