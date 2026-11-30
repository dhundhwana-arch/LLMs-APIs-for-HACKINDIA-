"""Tests for Module 6: Token usage tracking and configurable cost estimation."""

from fastapi.testclient import TestClient

from app.config import ModelPricing
from app.main import app
from app.services.usage_tracker import UsageTracker, usage_tracker


def test_usage_tracker_prefers_provider_tokens_and_labels_estimates():
    tracker = UsageTracker(
        pricing_table={
            "gpt-4o-mini": ModelPricing(input_per_1m_usd=0.15, output_per_1m_usd=0.60)
        }
    )

    rec1 = tracker.record_usage(
        request_id="req_1",
        model="gpt-4o-mini",
        provider="openai_compatible",
        endpoint="/api/v1/chat",
        duration_ms=120.5,
        input_tokens=1000,
        output_tokens=500,
    )
    assert rec1.usage_source == "provider"
    assert rec1.pricing_configured is True
    assert rec1.estimated_cost_usd is not None

    rec2 = tracker.record_usage(
        request_id="req_2",
        model="unpriced-model",
        provider="mock",
        endpoint="/api/v1/chat",
        duration_ms=40.0,
        fallback_input_text="hello world",
        fallback_output_text="hi there",
    )
    assert rec2.usage_source == "estimated"
    assert rec2.pricing_configured is False
    assert rec2.estimated_cost_usd is None


def test_usage_endpoints_return_summary_and_records():
    usage_tracker.clear()
    client = TestClient(app)
    client.post("/api/v1/chat", json={"message": "Track this token usage."})

    sum_res = client.get("/api/v1/usage/summary")
    assert sum_res.status_code == 200
    summary = sum_res.json()
    assert summary["total_requests"] >= 1
    assert summary["total_tokens"] > 0
    assert "not a final billing amount" in summary["cost_disclaimer"].lower()

    list_res = client.get("/api/v1/usage")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1
