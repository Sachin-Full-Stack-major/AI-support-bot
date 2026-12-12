const SESSION_KEY = "novasupport_session_id";
let sessionId = localStorage.getItem(SESSION_KEY) || "";

const chatMessagesEl = document.getElementById("chat-messages");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const sessionIdLabel = document.getElementById("session-id-label");
const contextTopicLabel = document.getElementById("context-topic-label");
const contextEntitiesLabel = document.getElementById("context-entities-label");
const engineBadge = document.getElementById("engine-badge");

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = String(text ?? "");
  return div.innerHTML;
}

// Tab switching
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");

    if (btn.dataset.tab === "logs") {
      loadLogsAndAnalytics();
    } else if (btn.dataset.tab === "faqs") {
      loadFaqs();
    }
  });
});

async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    engineBadge.textContent = `NLP: ${data.nlp.engine} (${data.nlp.indexed_faqs} FAQs)`;
  } catch {
    engineBadge.textContent = "NLP: Offline";
  }
}

function updateContextPanel(topic, entities) {
  sessionIdLabel.textContent = sessionId ? sessionId.slice(0, 12) + "..." : "new";
  contextTopicLabel.textContent = topic || "General";
  const entries = Object.entries(entities || {});
  contextEntitiesLabel.textContent = entries.length
    ? entries.map(([k, v]) => `${k}: ${v}`).join(", ")
    : "None yet";
}

function appendUserMessage(text) {
  const div = document.createElement("div");
  div.className = "msg user";
  div.textContent = text;
  chatMessagesEl.appendChild(div);
  chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
}

function appendBotMessage(data) {
  const div = document.createElement("div");
  div.className = "msg bot";

  const replyP = document.createElement("div");
  replyP.textContent = data.reply;
  div.appendChild(replyP);

  const meta = document.createElement("div");
  meta.className = "msg-meta";
  const pct = Math.round((data.confidence || 0) * 100);
  meta.innerHTML = `
    <span class="badge">${escapeHtml(data.intent)}</span>
    <span class="badge">${pct}% conf</span>
    <span class="badge">${escapeHtml(data.sentiment)}</span>
    <span class="badge">${escapeHtml(data.latency_ms)} ms</span>
    ${data.escalated ? `<span class="badge escalated">Escalated ${escapeHtml(data.ticket_id || "")}</span>` : ""}
  `;

  if (data.message_id) {
    const fbRow = document.createElement("span");
    fbRow.className = "feedback-row";

    const upBtn = document.createElement("button");
    upBtn.className = "fb-btn";
    upBtn.textContent = "Helpful";
    if (data.helpful === true) upBtn.classList.add("active-up");

    const downBtn = document.createElement("button");
    downBtn.className = "fb-btn";
    downBtn.textContent = "Not helpful";
    if (data.helpful === false) downBtn.classList.add("active-down");

    upBtn.onclick = async () => {
      await sendFeedback(data.message_id, true);
      upBtn.classList.add("active-up");
      downBtn.classList.remove("active-down");
    };
    downBtn.onclick = async () => {
      await sendFeedback(data.message_id, false);
      downBtn.classList.add("active-down");
      upBtn.classList.remove("active-up");
    };

    fbRow.appendChild(upBtn);
    fbRow.appendChild(downBtn);
    meta.appendChild(fbRow);
  }
  div.appendChild(meta);

  if (Array.isArray(data.suggested_followups) && data.suggested_followups.length > 0) {
    const followupsDiv = document.createElement("div");
    followupsDiv.className = "followups";
    data.suggested_followups.forEach((q) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "followup-chip";
      chip.textContent = q;
      chip.onclick = () => sendChatMessage(q);
      followupsDiv.appendChild(chip);
    });
    div.appendChild(followupsDiv);
  }

  chatMessagesEl.appendChild(div);
  chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
}

async function sendFeedback(messageId, helpful) {
  await fetch("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message_id: messageId, helpful }),
  });
}

async function sendChatMessage(text) {
  const trimmed = text.trim();
  if (!trimmed) return;
  appendUserMessage(trimmed);
  chatInput.value = "";

  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message: trimmed,
      session_id: sessionId || null,
      user_id: "web_user",
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    appendBotMessage({
      reply: data.detail || "Something went wrong.",
      intent: "error",
      confidence: 0,
      sentiment: "neutral",
      latency_ms: 0,
    });
    return;
  }

  sessionId = data.session_id;
  localStorage.setItem(SESSION_KEY, sessionId);
  updateContextPanel(data.topic, data.entities);
  appendBotMessage(data);
}

async function loadExistingSession() {
  chatMessagesEl.innerHTML = "";
  if (!sessionId) {
    updateContextPanel("General", {});
    appendBotMessage({
      reply: "Welcome to NovaSupport AI! Ask me about orders, shipping, returns, billing, or account access.",
      intent: "greeting",
      confidence: 1,
      sentiment: "neutral",
      latency_ms: 0,
      suggested_followups: [
        "How do I track my order status?",
        "What is your return policy?",
        "How long does shipping take?",
      ],
    });
    return;
  }

  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}/history`);
  const data = await res.json();
  updateContextPanel(data.session.current_topic, data.session.entities);

  if (!data.history.length) {
    appendBotMessage({
      reply: "Session ready! How can I assist you today?",
      intent: "greeting",
      confidence: 1,
      sentiment: "neutral",
      latency_ms: 0,
    });
    return;
  }

  data.history.forEach((turn) => {
    appendUserMessage(turn.user_message);
    appendBotMessage({
      reply: turn.bot_reply,
      intent: turn.intent,
      confidence: turn.confidence,
      sentiment: turn.sentiment,
      latency_ms: turn.latency_ms,
      escalated: turn.escalated,
      ticket_id: turn.ticket_id,
      message_id: turn.id,
      helpful: turn.helpful,
      suggested_followups: [],
    });
  });
}

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendChatMessage(chatInput.value);
});

document.querySelectorAll(".sample-btn").forEach((btn) => {
  btn.addEventListener("click", () => sendChatMessage(btn.textContent));
});

document.getElementById("new-session-btn").addEventListener("click", () => {
  sessionId = "";
  localStorage.removeItem(SESSION_KEY);
  loadExistingSession();
});

// Logs & Analytics
async function loadLogsAndAnalytics() {
  const search = document.getElementById("log-search").value.trim();
  const escalatedOnly = document.getElementById("log-escalated-only").checked;
  const params = new URLSearchParams({ limit: "50" });
  if (search) params.set("search", search);
  if (escalatedOnly) params.set("escalated_only", "true");

  const [analyticsRes, logsRes, ticketsRes] = await Promise.all([
    fetch("/api/analytics"),
    fetch(`/api/logs?${params.toString()}`),
    fetch("/api/tickets"),
  ]);

  const analytics = await analyticsRes.json();
  const logsData = await logsRes.json();
  const ticketsData = await ticketsRes.json();

  const cardsEl = document.getElementById("analytics-cards");
  const helpfulLabel =
    analytics.helpful_rate_pct === null ? "—" : `${analytics.helpful_rate_pct}%`;
  cardsEl.innerHTML = `
    <div class="stat-card"><div class="stat-label">Total Interactions</div><div class="stat-value">${analytics.total_interactions}</div></div>
    <div class="stat-card"><div class="stat-label">Unique Sessions</div><div class="stat-value">${analytics.total_sessions}</div></div>
    <div class="stat-card"><div class="stat-label">Avg Confidence</div><div class="stat-value">${Math.round(analytics.avg_confidence * 100)}%</div></div>
    <div class="stat-card"><div class="stat-label">Avg Latency</div><div class="stat-value">${analytics.avg_latency_ms} ms</div></div>
    <div class="stat-card"><div class="stat-label">Escalation Rate</div><div class="stat-value">${analytics.escalation_rate_pct}%</div></div>
    <div class="stat-card"><div class="stat-label">Helpful Rating</div><div class="stat-value">${helpfulLabel}</div></div>
  `;

  const chipsEl = document.getElementById("intent-chips");
  chipsEl.innerHTML = analytics.top_intents.length
    ? analytics.top_intents
        .map(
          (i) =>
            `<span class="pill">${escapeHtml(i.intent)} (${i.count} • ${Math.round(
              i.avg_confidence * 100
            )}%)</span>`
        )
        .join("")
    : `<span class="muted">No interactions logged yet.</span>`;

  const tbody = document.getElementById("logs-tbody");
  tbody.innerHTML = logsData.items
    .map((row) => {
      const fb =
        row.helpful === null ? "—" : row.helpful ? "Helpful" : "Not helpful";
      return `
        <tr>
          <td>${escapeHtml(row.created_at.slice(0, 19).replace("T", " "))}</td>
          <td><code>${escapeHtml(row.session_id.slice(0, 8))}</code></td>
          <td>${escapeHtml(row.user_message)}</td>
          <td><span class="pill">${escapeHtml(row.intent)}</span><br/><small>${escapeHtml(row.topic)}</small></td>
          <td>${Math.round(row.confidence * 100)}%</td>
          <td>${escapeHtml(row.sentiment)}</td>
          <td>${row.latency_ms} ms</td>
          <td>${fb}</td>
        </tr>
      `;
    })
    .join("");

  const ticketsBody = document.getElementById("tickets-tbody");
  ticketsBody.innerHTML = ticketsData.items.length
    ? ticketsData.items
        .map(
          (t) => `
          <tr>
            <td><code>${escapeHtml(t.ticket_id)}</code></td>
            <td><code>${escapeHtml(t.session_id.slice(0, 8))}</code></td>
            <td>${escapeHtml(t.reason)}</td>
            <td>${escapeHtml(t.context_topic)}</td>
            <td>${escapeHtml(t.last_message)}</td>
            <td><span class="pill">${escapeHtml(t.status)}</span></td>
            <td>${escapeHtml(t.created_at.slice(0, 19).replace("T", " "))}</td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="7">No escalated tickets yet.</td></tr>`;
}

document.getElementById("refresh-logs-btn").addEventListener("click", loadLogsAndAnalytics);
document.getElementById("log-search").addEventListener("input", loadLogsAndAnalytics);
document.getElementById("log-escalated-only").addEventListener("change", loadLogsAndAnalytics);

// Knowledge Base
async function loadFaqs() {
  const res = await fetch("/api/faqs");
  const faqs = await res.json();
  document.getElementById("faq-count").textContent = faqs.length;

  const listEl = document.getElementById("faq-list");
  listEl.innerHTML = faqs
    .map(
      (f) => `
      <div class="faq-item">
        <div class="faq-item-head">
          <div>
            <span class="pill">${escapeHtml(f.category)}</span>
            <code>${escapeHtml(f.intent)}</code>
          </div>
          <button class="btn-secondary btn-sm" onclick="deleteFaq(${f.id})">Delete</button>
        </div>
        <strong>${escapeHtml(f.question)}</strong>
        <p>${escapeHtml(f.answer)}</p>
      </div>`
    )
    .join("");
}

window.deleteFaq = async (id) => {
  await fetch(`/api/faqs/${id}`, { method: "DELETE" });
  loadFaqs();
  loadHealth();
};

document.getElementById("faq-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const patternsRaw = document.getElementById("faq-patterns").value;
  const patterns = patternsRaw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  const payload = {
    category: document.getElementById("faq-category").value,
    intent: document.getElementById("faq-intent").value,
    question: document.getElementById("faq-question").value,
    answer: document.getElementById("faq-answer").value,
    patterns,
    followups: [],
  };

  const res = await fetch("/api/faqs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (res.ok) {
    e.target.reset();
    loadFaqs();
    loadHealth();
  }
});

loadHealth();
loadExistingSession();
