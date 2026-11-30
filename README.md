# LLM API LAB

**By Divyesh Bambhaniya** (`dhundhwana-arch`)  
*HackIndia Hackathon Demo — Production-Oriented LLM API Integration Platform*

**LLM API LAB** is a practical, beginner-friendly FastAPI + Vanilla JS platform that demonstrates how to integrate Large Language Model (LLM) APIs into real software safely and cleanly. Instead of a generic chatbot, it implements seven focused engineering modules with a provider-independent adapter layer, a zero-cost Mock provider, and a live developer dashboard.

---

## Key Features (7 Learning Modules)

1. **Module 1 — Call a Model Safely**: Environment-based credentials, connection/request timeouts, provider-independent adapter (`OpenAICompatibleAdapter` + `MockLLMAdapter`), and secret-safe `/health` endpoint.
2. **Module 2 — Design Messages That Behave**: Strict separation of `system` instructions from `user`/`assistant` history, configurable temperature/max_tokens, turn limits, and character-size validation.
3. **Module 3 — Stream Replies to the UI**: Real-time Server-Sent Events (SSE) token streaming (`POST /api/v1/chat/stream`), incremental browser rendering, loading indicator, and `AbortController` cancellation.
4. **Module 4 — Return JSON Your App Can Use**: Provider JSON mode + safe fallback extraction + strict Pydantic schema validation (`summary`, `key_points`, `confidence`, `next_steps`).
5. **Module 5 — Handle Failures and Limits**: Structured error taxonomy (`401`, `402`, `429`, `504`, `503`, `400`, `413`, `502`, `422`), bounded exponential backoff retries, `Retry-After` handling, request IDs, and secret redaction.
6. **Module 6 — Track Tokens and Cost**: Prefers actual provider usage, labels fallback estimates clearly, uses configurable per-model pricing (never invents prices), and displays a clear billing disclaimer.
7. **Module 7 — Ship the Repo Proof**: Automated Pytest suite, `Dockerfile`, `.env.example`, `.gitignore`, architecture/API docs, HackIndia demo script, and checklists.

---

## Local Setup Instructions (Linux / macOS / Android Termux)

1. **Enter the project directory:**
   ```bash
   cd llm-api-lab
   ```
2. **Create and activate a virtual environment (optional on Termux, recommended on desktop):**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   By default, `LLM_PROVIDER=mock` runs completely offline with no API key or cost. To use a live OpenAI-compatible provider, set `LLM_PROVIDER=openai_compatible`, `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` in `.env`.
5. **Run the server:**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
6. **Open in your browser:**
   - Developer Dashboard: `http://127.0.0.1:8000/`
   - Interactive Swagger API Docs: `http://127.0.0.1:8000/docs`

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [API Reference](docs/API_REFERENCE.md)
- [7 Learning Modules Guide](docs/MODULES.md)
- [HackIndia Demo Script](docs/DEMO_SCRIPT.md)

---

## Project Status

- **Completed**: All 7 backend/frontend modules, provider adapter layer, MockLLMAdapter, dark developer dashboard, documentation, Dockerfile, and automated test suite.
- **In Progress**: Local verification and GitHub repository publication by the developer.
- **Planned**: Optional persistent SQLite/PostgreSQL usage log storage, rate-limiter middleware per client IP, and multi-provider preset switching in UI.

*(Note: This project is not yet deployed to a public cloud URL until you push and deploy it.)*

---

## Deployment Guide (Free / Low-Cost Platforms)

### Option A: Render (Free Web Service)
1. Push `llm-api-lab` to GitHub under `dhundhwana-arch/llm-api-lab`.
2. In Render, click **New + -> Web Service** and connect the repository.
3. Set **Build Command**: `pip install -r requirements.txt`
4. Set **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variables (`LLM_PROVIDER=mock` for free public demo, or `openai_compatible` + your key).

### Option B: Docker (Desktop / Cloud)
```bash
docker build -t llm-api-lab .
docker run -p 8000:8000 --env-file .env llm-api-lab
```

---

## Screenshot Checklist (For GitHub & HackIndia)

- [ ] `01_chat_playground.png` — Chat Playground with System Prompt preset & multi-turn transcript
- [ ] `02_streaming_sse.png` — Streaming Demo showing incremental output & cancel button
- [ ] `03_structured_json.png` — Validated JSON output + Pydantic rejection demo
- [ ] `04_error_simulator.png` — Controlled 429 / 401 error response with `request_id`
- [ ] `05_usage_dashboard.png` — Token & Cost Dashboard showing real session counts

## GitHub Repository Checklist

- [ ] `.env` is NOT committed (only `.env.example` with placeholders)
- [ ] All tests pass (`pytest -v`)
- [ ] `README.md`, `LICENSE`, `.gitignore`, and `docs/` are present
- [ ] Screenshots added to `docs/` or `README.md` after running locally
- [ ] Repository description and topics (`fastapi`, `llm`, `hackindia`, `python`) set on GitHub
