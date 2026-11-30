# Architecture — LLM API LAB

## High-Level Design

`LLM API LAB` follows a clean 3-layer architecture so beginners can trace every request from the browser to the LLM adapter:

1. **Presentation Layer (`app/static/`)**
   - `index.html`, `styles.css`, `app.js`
   - Communicates exclusively with FastAPI backend endpoints (`/api/v1/*`, `/health`).
   - Never holds or reads LLM API keys.

2. **API & Validation Layer (`app/main.py`, `app/api/routes.py`, `app/schemas.py`)**
   - Validates all incoming payloads with Pydantic (`ChatRequest`, `StructuredChatRequest`, `ErrorSimulateRequest`).
   - Generates a unique `request_id` (`req_<hex>`) for every call.
   - Maps `LLMAppError` exceptions to clean HTTP status codes and sanitized JSON error responses.

3. **Service & Adapter Layer (`app/services/`)**
   - `prompt_builder.py`: Isolates `system` instructions from `user`/`assistant` history and enforces character/turn limits.
   - `llm_client.py`: Provider-independent `BaseLLMAdapter` with `OpenAICompatibleAdapter` (HTTPX async) and `MockLLMAdapter`.
   - `streaming.py`: Converts adapter chunks into `text/event-stream` SSE frames (`chunk`, `done`, `error`).
   - `structured_output.py`: Extracts JSON (direct, fenced, or substring fallback) and validates it against `StructuredAnalysis`.
   - `error_handler.py`: Handles HTTP status mapping, secret redaction, and bounded exponential backoff retries.
   - `usage_tracker.py`: Records tokens, duration, and configurable cost estimates in a thread-safe in-memory store.
