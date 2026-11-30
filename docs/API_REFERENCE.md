# API Reference — LLM API LAB

Base URL (local): `http://127.0.0.1:8000`

## Endpoints

### `GET /health`
Returns service health and sanitized configuration (never exposes `LLM_API_KEY`).

### `GET /api/v1/models`
Returns active provider mode, model name, pricing configuration status, request limits, and built-in system prompt presets.

### `POST /api/v1/chat`
Non-streaming chat completion.
- **Request**: `{ "message": "...", "system_prompt": "...", "history": [], "temperature": 0.7, "max_tokens": 512 }`
- **Response**: `{ "request_id": "req_...", "model": "...", "provider": "...", "reply": "...", "usage": {...}, "messages_sent_count": 2 }`

### `POST /api/v1/chat/stream`
Server-Sent Events (`text/event-stream`) incremental streaming.
- **Events**:
  - `data: {"type":"chunk","content":"...","request_id":"req_..."}`
  - `data: {"type":"done","request_id":"req_...","usage":{...}}`
  - `data: {"type":"error","error_code":"...","message":"...","request_id":"req_..."}`

### `POST /api/v1/chat/json`
Structured JSON completion validated against `StructuredAnalysis`:
```json
{
  "summary": "string",
  "key_points": ["string"],
  "confidence": 0.0,
  "next_steps": ["string"]
}
```
Optional field `"simulate_malformed": true` tests Pydantic rejection in mock mode (`422 Unprocessable Entity`).

### `POST /api/v1/demo/error`
Controlled error simulator (`invalid_credentials`, `insufficient_credits`, `rate_limit`, `timeout`, `network_failure`, `invalid_request`, `context_length`, `provider_error`, `malformed_json`).

### `GET /api/v1/usage`
Returns recent per-request `UsageRecord` items (default `limit=50`).

### `GET /api/v1/usage/summary`
Returns aggregated `UsageSummary` (`total_requests`, `total_tokens`, `total_estimated_cost_usd`, `cost_disclaimer`).
