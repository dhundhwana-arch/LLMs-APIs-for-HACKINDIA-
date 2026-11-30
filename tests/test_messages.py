"""Tests for Module 2: Message building, validation, and mock provider behavior."""

from fastapi.testclient import TestClient

from app.main import app
from app.schemas import HistoryMessage
from app.services.prompt_builder import SYSTEM_PROMPT_EXAMPLES, build_messages


def test_build_messages_isolates_system_prompt_and_limits_history():
    history = [
        HistoryMessage(role="user", content=f"Turn {i}") for i in range(15)
    ]
    msgs = build_messages(
        system_prompt="System rule",
        user_message="Current question",
        history=history,
        max_request_chars=8000,
        max_history_turns=4,
    )
    assert msgs[0] == {"role": "system", "content": "System rule"}
    assert msgs[-1] == {"role": "user", "content": "Current question"}
    # 1 system + 4 trimmed history + 1 current user = 6
    assert len(msgs) == 6


def test_chat_endpoint_rejects_blank_message():
    client = TestClient(app)
    res = client.post("/api/v1/chat", json={"message": "   "})
    assert res.status_code == 422
    body = res.json()
    assert body["error_code"] == "invalid_request"
    assert "request_id" in body


def test_chat_endpoint_changes_style_with_system_prompt():
    client = TestClient(app)
    res = client.post(
        "/api/v1/chat",
        json={
            "message": "Why use backend proxies for LLM APIs?",
            "system_prompt": SYSTEM_PROMPT_EXAMPLES["bullet_summarizer"],
            "temperature": 0.3,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["provider"] == "mock"
    assert "- " in body["reply"]
