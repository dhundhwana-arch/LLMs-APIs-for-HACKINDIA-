"use strict";

const state = {
  history: [],
  presets: {},
  streamController: null,
};

// Navigation
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    const target = document.getElementById(btn.dataset.section);
    if (target) target.classList.add("active");
    if (btn.dataset.section === "usage-dashboard") {
      refreshUsageDashboard();
    }
  });
});

async function loadInitialState() {
  try {
    const [healthRes, modelsRes] = await Promise.all([
      fetch("/health"),
      fetch("/api/v1/models"),
    ]);
    const health = await healthRes.json();
    const models = await modelsRes.json();

    const dot = document.getElementById("health-dot");
    dot.classList.add(health.status === "ok" ? "ok" : "err");
    document.getElementById("health-provider").textContent = `Provider: ${health.provider_mode}`;
    document.getElementById("health-model").textContent = `Model: ${health.model}`;
    document.getElementById("health-key").textContent =
      `API Key: ${health.api_key_configured ? "Configured (hidden)" : "Not set (Mock mode)"}`;

    state.presets = models.system_prompt_examples || {};
    const presetSelect = document.getElementById("chat-preset");
    const systemBox = document.getElementById("chat-system");
    if (state.presets[presetSelect.value]) {
      systemBox.value = state.presets[presetSelect.value];
    }
    presetSelect.addEventListener("change", () => {
      if (state.presets[presetSelect.value]) {
        systemBox.value = state.presets[presetSelect.value];
      }
    });
  } catch (err) {
    document.getElementById("health-dot").classList.add("err");
    document.getElementById("health-provider").textContent = "Backend unreachable";
  }
}

// 1. Chat Playground
const tempSlider = document.getElementById("chat-temp");
tempSlider.addEventListener("input", () => {
  document.getElementById("chat-temp-val").textContent = tempSlider.value;
});

function renderTranscript() {
  const box = document.getElementById("chat-history-box");
  document.getElementById("chat-turns-badge").textContent = `${state.history.length} turns`;
  if (state.history.length === 0) {
    box.innerHTML = '<p class="muted">No messages yet. Send a message to start a multi-turn conversation.</p>';
    return;
  }
  box.innerHTML = "";
  state.history.forEach((turn) => {
    const div = document.createElement("div");
    div.className = `msg-bubble ${turn.role}`;
    const roleEl = document.createElement("div");
    roleEl.className = "msg-role";
    roleEl.textContent = turn.role;
    const textEl = document.createElement("div");
    textEl.textContent = turn.content;
    div.appendChild(roleEl);
    div.appendChild(textEl);
    box.appendChild(div);
  });
  box.scrollTop = box.scrollHeight;
}

document.getElementById("chat-clear-btn").addEventListener("click", () => {
  state.history = [];
  renderTranscript();
  document.getElementById("chat-meta-box").textContent = "";
});

document.getElementById("chat-send-btn").addEventListener("click", async () => {
  const inputEl = document.getElementById("chat-input");
  const message = inputEl.value.trim();
  if (!message) return;

  const sendBtn = document.getElementById("chat-send-btn");
  sendBtn.disabled = true;
  document.getElementById("chat-meta-box").textContent = "Sending request...";

  try {
    const res = await fetch("/api/v1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        system_prompt: document.getElementById("chat-system").value,
        history: state.history,
        temperature: parseFloat(tempSlider.value),
        max_tokens: parseInt(document.getElementById("chat-max-tokens").value, 10) || 512,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      document.getElementById("chat-meta-box").textContent =
        `Error ${res.status} (${data.error_code}): ${data.message}`;
      return;
    }

    state.history.push({ role: "user", content: message });
    state.history.push({ role: "assistant", content: data.reply });
    inputEl.value = "";
    renderTranscript();
    document.getElementById("chat-meta-box").textContent =
      `req=${data.request_id} | tokens=${data.usage.total_tokens} (${data.usage.usage_source}) | ${data.usage.duration_ms}ms`;
    refreshUsageDashboard();
  } catch (err) {
    document.getElementById("chat-meta-box").textContent = `Network error: ${err.message}`;
  } finally {
    sendBtn.disabled = false;
  }
});

// 2. Streaming Demo (SSE via fetch + ReadableStream)
document.getElementById("stream-start-btn").addEventListener("click", async () => {
  const prompt = document.getElementById("stream-input").value.trim() ||
    "Explain how Server-Sent Events stream LLM tokens incrementally.";
  const outputEl = document.getElementById("stream-output");
  const metaEl = document.getElementById("stream-meta");
  const startBtn = document.getElementById("stream-start-btn");
  const cancelBtn = document.getElementById("stream-cancel-btn");
  const indicator = document.getElementById("stream-indicator");

  state.streamController = new AbortController();
  outputEl.textContent = "";
  metaEl.textContent = "";
  startBtn.disabled = true;
  cancelBtn.disabled = false;
  indicator.classList.remove("hidden");

  try {
    const res = await fetch("/api/v1/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: prompt }),
      signal: state.streamController.signal,
    });

    if (!res.ok || !res.body) {
      outputEl.textContent = `Stream failed with HTTP ${res.status}`;
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n\n");
      buffer = lines.pop() || "";

      for (const frame of lines) {
        if (!frame.startsWith("data:")) continue;
        const jsonStr = frame.slice(5).trim();
        if (!jsonStr) continue;
        const evt = JSON.parse(jsonStr);
        if (evt.type === "chunk") {
          outputEl.textContent += evt.content;
        } else if (evt.type === "done") {
          metaEl.textContent =
            `Completed | req=${evt.request_id} | tokens=${evt.usage.total_tokens} | ${evt.usage.duration_ms}ms`;
          refreshUsageDashboard();
        } else if (evt.type === "error") {
          metaEl.textContent = `Stream error (${evt.error_code}): ${evt.message}`;
        }
      }
    }
  } catch (err) {
    if (err.name === "AbortError") {
      metaEl.textContent = "Streaming cancelled by user.";
    } else {
      metaEl.textContent = `Connection interrupted: ${err.message}`;
    }
  } finally {
    startBtn.disabled = false;
    cancelBtn.disabled = true;
    indicator.classList.add("hidden");
    state.streamController = null;
  }
});

document.getElementById("stream-cancel-btn").addEventListener("click", () => {
  if (state.streamController) {
    state.streamController.abort();
  }
});

// 3. Structured JSON Demo
document.getElementById("json-run-btn").addEventListener("click", async () => {
  const prompt = document.getElementById("json-input").value.trim() ||
    "Analyze the benefits of schema validation in LLM applications.";
  const simulateMalformed = document.getElementById("json-simulate-malformed").checked;
  const outputEl = document.getElementById("json-output");
  const badgeEl = document.getElementById("json-status-badge");
  const metaEl = document.getElementById("json-meta");

  badgeEl.textContent = "Validating...";
  outputEl.textContent = "Requesting structured output...";

  try {
    const res = await fetch("/api/v1/chat/json", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt, simulate_malformed: simulateMalformed }),
    });
    const data = await res.json();
    if (!res.ok) {
      badgeEl.textContent = `Rejected (${res.status})`;
      outputEl.textContent = JSON.stringify(data, null, 2);
      metaEl.textContent = `Validation rejected malformed output | req=${data.request_id}`;
      return;
    }
    badgeEl.textContent = "Pydantic Validated";
    outputEl.textContent = JSON.stringify(data.data, null, 2);
    metaEl.textContent = `parse_method=${data.parse_method} | req=${data.request_id} | tokens=${data.usage.total_tokens}`;
    refreshUsageDashboard();
  } catch (err) {
    badgeEl.textContent = "Error";
    outputEl.textContent = `Network error: ${err.message}`;
  }
});

// 4. Error Simulator
document.querySelectorAll(".err-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const errorType = btn.dataset.err;
    const outputEl = document.getElementById("error-output");
    outputEl.textContent = `Simulating ${errorType}...`;
    try {
      const res = await fetch("/api/v1/demo/error", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ error_type: errorType, retry_after_seconds: 3 }),
      });
      const data = await res.json();
      outputEl.textContent = JSON.stringify({ http_status: res.status, ...data }, null, 2);
    } catch (err) {
      outputEl.textContent = `Error: ${err.message}`;
    }
  });
});

// 5. Usage Dashboard
async function refreshUsageDashboard() {
  try {
    const [sumRes, listRes] = await Promise.all([
      fetch("/api/v1/usage/summary"),
      fetch("/api/v1/usage?limit=25"),
    ]);
    const summary = await sumRes.json();
    const records = await listRes.json();

    document.getElementById("kpi-requests").textContent = summary.total_requests;
    document.getElementById("kpi-tokens").textContent = summary.total_tokens;
    document.getElementById("kpi-cost").textContent =
      summary.total_estimated_cost_usd !== null
        ? `$${summary.total_estimated_cost_usd.toFixed(6)}`
        : "Not configured";
    document.getElementById("usage-disclaimer").textContent = summary.cost_disclaimer;

    const tbody = document.getElementById("usage-table-body");
    if (!records.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="muted">No requests recorded yet.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    records.forEach((r) => {
      const tr = document.createElement("tr");
      const costText = r.estimated_cost_usd !== null ? `$${r.estimated_cost_usd.toFixed(6)}` : "N/A";
      tr.innerHTML = `
        <td><code>${r.request_id}</code></td>
        <td><code>${r.endpoint}</code></td>
        <td>${r.model}</td>
        <td>${r.usage_source}</td>
        <td>${r.input_tokens} / ${r.output_tokens} / ${r.total_tokens}</td>
        <td>${costText}</td>
        <td>${r.duration_ms}ms</td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    // Ignore transient UI refresh errors
  }
}

document.getElementById("usage-refresh-btn").addEventListener("click", refreshUsageDashboard);

loadInitialState();
refreshUsageDashboard();
