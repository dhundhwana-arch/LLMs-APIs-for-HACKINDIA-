"""Tests for Module 4: Structured JSON parsing and Pydantic validation."""

from fastapi.testclient import TestClient

from app.main import app
from app.services.error_handler import MalformedStructuredOutputError
from app.services.structured_output import parse_and_validate_structured_output


def test_structured_json_endpoint_returns_validated_schema():
    client = TestClient(app)
    res = client.post(
        "/api/v1/chat/json",
        json={"prompt": "Evaluate adding retries to an LLM API client."},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["validated"] is True
    data = body["data"]
    assert isinstance(data["summary"], str) and len(data["summary"]) > 0
    assert isinstance(data["key_points"], list) and len(data["key_points"]) >= 1
    assert 0.0 <= data["confidence"] <= 1.0
    assert isinstance(data["next_steps"], list) and len(data["next_steps"]) >= 1


def test_structured_json_endpoint_rejects_malformed_output():
    client = TestClient(app)
    res = client.post(
        "/api/v1/chat/json",
        json={
            "prompt": "Trigger malformed output",
            "simulate_malformed": True,
        },
    )
    assert res.status_code == 422
    body = res.json()
    assert body["error_code"] == "malformed_structured_output"


def test_fenced_json_fallback_parses_cleanly():
    fenced = """Here is the result:
```json
{
  "summary": "Fenced JSON works",
  "key_points": ["Point A"],
  "confidence": 0.85,
  "next_steps": ["Step 1"]
}
```"""
    parsed, method = parse_and_validate_structured_output(fenced)
    assert method == "fenced_json_fallback"
    assert parsed.confidence == 0.85


def test_invalid_confidence_raises_structured_error():
    bad = '{"summary": "Ok", "key_points": ["A"], "confidence": 1.9, "next_steps": ["B"]}'
    try:
        parse_and_validate_structured_output(bad)
        assert False, "Expected MalformedStructuredOutputError"
    except MalformedStructuredOutputError:
        pass
