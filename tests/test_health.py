"""Tests for Module 1: Health endpoint & API key security."""

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app


def test_health_returns_ok_without_exposing_secrets():
    fake_secret = "sk-super-secret-test-key-99999"

    def override_settings():
        return Settings(
            llm_provider="openai_compatible",
            llm_api_key=fake_secret,
            llm_base_url="https://api.openai.com/v1",
            llm_model="gpt-4o-mini",
        )

    app.dependency_overrides[get_settings] = override_settings
    try:
        client = TestClient(app)
        res = client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["api_key_configured"] is True
        assert fake_secret not in res.text
    finally:
        app.dependency_overrides.clear()


def test_models_endpoint_lists_presets_and_limits():
    client = TestClient(app)
    res = client.get("/api/v1/models")
    assert res.status_code == 200
    body = res.json()
    assert "system_prompt_examples" in body
    assert "technical_mentor" in body["system_prompt_examples"]
    assert "limits" in body
