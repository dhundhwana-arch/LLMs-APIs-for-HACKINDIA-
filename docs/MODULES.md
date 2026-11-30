# The 7 Learning Modules — LLM API LAB

1. **Module 1 — Call a Model Safely**: Credentials live only in `.env` on the backend. Requests use `httpx.Timeout` and a provider-independent adapter (`BaseLLMAdapter`).
2. **Module 2 — Design Messages That Behave**: `build_messages()` places `system` first, restricts `history` to `user`/`assistant`, and enforces `max_history_turns` and `max_request_chars`.
3. **Module 3 — Stream Replies to the UI**: `StreamingResponse` emits SSE frames as tokens arrive; the browser reads the stream incrementally with `ReadableStream` and supports `AbortController` cancellation.
4. **Module 4 — Return JSON Your App Can Use**: Enables JSON mode when supported, applies safe code-fence/substring fallback parsing, and validates every field with Pydantic `StructuredAnalysis`.
5. **Module 5 — Handle Failures and Limits**: Retries only transient errors (`429`, `504`, `503`, `502`) with bounded exponential backoff and `Retry-After` respect; never retries `400`, `401`, `402`, `413`, or `422`.
6. **Module 6 — Track Tokens and Cost**: Records provider token counts when available, labels fallback estimates as `"estimated"`, and computes USD cost only when pricing is explicitly configured.
7. **Module 7 — Ship the Repo Proof**: Ships with Pytest tests, `Dockerfile`, `.env.example`, `.gitignore`, `LICENSE`, and HackIndia demo docs.
