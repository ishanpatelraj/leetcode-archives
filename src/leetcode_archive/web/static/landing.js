const byId = (id) => document.getElementById(id);

let statusPollTimer = null;

async function readJson(url, options) {
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

async function checkLocalServer() {
  const badge = byId("server-conn-badge");
  try {
    const status = await readJson("/api/status");
    badge.classList.add("is-ok");
    if (status.job_running) {
      badge.textContent = "Export running";
      startPolling();
    } else if (status.has_credentials) {
      badge.textContent = "Local server ready (.env detected)";
    } else {
      badge.textContent = "Local server ready";
    }
  } catch {
    badge.textContent = "Start via: python -m leetcode_archive web";
  }
}

function setAuthFeedback(message, isError = false) {
  const el = byId("auth-feedback");
  el.textContent = message;
  el.classList.toggle("is-error", isError);
}

async function pollExportStatus() {
  try {
    const status = await readJson("/api/status");
    const badge = byId("server-conn-badge");
    if (status.job_error) {
      setAuthFeedback(`Error: ${status.job_error}`, true);
      badge.textContent = "Error";
    } else {
      setAuthFeedback(status.job_message || "Running...");
      badge.textContent = status.job_running ? "Export running" : "Local server ready";
    }

    if (!status.job_running) {
      clearInterval(statusPollTimer);
      statusPollTimer = null;
      byId("auth-submit-btn").disabled = false;
    }
  } catch {
    clearInterval(statusPollTimer);
    statusPollTimer = null;
    byId("auth-submit-btn").disabled = false;
  }
}

function startPolling() {
  if (statusPollTimer) {
    clearInterval(statusPollTimer);
  }
  statusPollTimer = setInterval(pollExportStatus, 1400);
}

for (const btn of document.querySelectorAll(".toggle-vis-btn")) {
  btn.addEventListener("click", () => {
    const target = byId(btn.dataset.target);
    const hidden = target.type === "password";
    target.type = hidden ? "text" : "password";
    btn.textContent = hidden ? "Hide" : "Show";
  });
}

byId("auth-export-form").addEventListener("submit", async (event) => {
  event.preventDefault();

  const sessionCookie = byId("input-session").value.trim();
  const csrfToken = byId("input-csrf").value.trim();
  const mode = byId("input-mode").value;
  const rawLimit = byId("input-limit").value.trim();
  const acceptedOnly = byId("input-accepted").checked;

  if (!sessionCookie || !csrfToken) {
    setAuthFeedback("Both LEETCODE_SESSION and csrftoken are required.", true);
    return;
  }

  byId("auth-submit-btn").disabled = true;
  setAuthFeedback("Authenticating and starting local export...");

  try {
    await readJson("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode,
        limit: rawLimit ? Number(rawLimit) : null,
        accepted_only: acceptedOnly,
        session_cookie: sessionCookie,
        csrf_token: csrfToken,
      }),
    });

    byId("input-session").value = "";
    byId("input-csrf").value = "";
    setAuthFeedback("Started. Tracking progress from local server...");
    startPolling();
  } catch (err) {
    setAuthFeedback(`Could not start export: ${err.message}`, true);
    byId("auth-submit-btn").disabled = false;
  }
});

byId("waitlist-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const email = byId("waitlist-email").value.trim();
  const note = byId("waitlist-note");
  if (!email || !email.includes("@")) {
    note.textContent = "Please enter a valid email address.";
    return;
  }
  note.textContent = `Recorded locally for ${email}. No external network request was sent.`;
  byId("waitlist-email").value = "";
});

checkLocalServer();
