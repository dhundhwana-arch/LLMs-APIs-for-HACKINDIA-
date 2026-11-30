"""Tests for Module 3: Server-Sent Events (SSE) streaming."""

import json
from fastapi.testclient import TestClient

from app.main import app


def test_streaming_endpoint_emits_sse_chunks_and_done_event():
    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/v1/chat/stream",
        json={"message": "Explain SSE streaming briefly."},
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")
        raw_lines = [line for line in response.iter_lines() if line]

    data_frames = [line for line in raw_lines if line.startswith("data:")]
    assert len(data_frames) >= 2

    events = [json.loads(frame[len("data:"):].strip()) for frame in data_frames]
    chunk_events = [e for e in events if e["type"] == "chunk"]
    done_events = [e for e in events if e["type"] == "done"]

    assert len(chunk_events) >= 1
    assert len(done_events) == 1
    assert "usage" in done_events[0]
    assert done_events[0]["usage"]["total_tokens"] > 0
