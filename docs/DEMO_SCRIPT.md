# HackIndia Judge Demo Script — LLM API LAB

**Duration:** ~3 minutes  
**Presenter:** Divyesh Bambhaniya

1. **Introduction (20s)**
   - Open `http://127.0.0.1:8000/`.
   - Point out the sidebar status card: *"Notice the app runs in Mock mode by default with zero API key exposure—ready for offline/hackathon judging, and switchable to any OpenAI-compatible API via `.env`."*

2. **Module 1 & 2 — Chat Playground (40s)**
   - Select **Bullet Summarizer** preset, send `"Explain why API keys belong on the backend."`
   - Switch to **Socratic Tutor**, send the same prompt—show how isolated system instructions change behavior without polluting user history.

3. **Module 3 — Real-Time SSE Streaming (35s)**
   - Open **Streaming Demo**, click **Start Streaming** to show incremental token arrival.
   - Start a second stream and click **Cancel Generation** mid-flight to demonstrate `AbortController` cancellation.

4. **Module 4 — Structured JSON + Validation (35s)**
   - Open **Structured JSON Demo** and run a normal prompt -> show `Pydantic Validated` badge.
   - Check **Simulate malformed JSON** and run again -> show `422` rejection so bad LLM output never crashes downstream code.

5. **Module 5 — Controlled Error Simulator (25s)**
   - Open **API Error Simulator**, click **429 Rate Limit** and **401 Invalid Credentials** -> highlight `request_id`, `retryable`, `Retry-After`, and zero leaked secrets.

6. **Module 6 & 7 — Token Dashboard & Tests (25s)**
   - Open **Token & Cost Dashboard** to show live session counts and honest billing disclaimer.
   - Mention the automated Pytest suite (`pytest -v`) covering all modules.
