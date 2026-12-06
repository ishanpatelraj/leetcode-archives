const el = (id) => document.getElementById(id);

let currentCode = "";
let pollTimer = null;

async function fetchJson(url, options) {
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function renderPills(containerId, entries) {
  const container = el(containerId);
  container.innerHTML = "";
  if (!entries.length) {
    container.innerHTML = '<span class="muted">None yet</span>';
    return;
  }
  for (const [label, count] of entries) {
    const span = document.createElement("span");
    span.className = "pill";
    span.textContent = count !== null ? `${label}: ${count}` : label;
    container.appendChild(span);
  }
}

async function loadStats() {
  const [stats, status] = await Promise.all([
    fetchJson("/api/stats"),
    fetchJson("/api/status"),
  ]);

  el("archive-path").textContent = status.archive_dir;
  el("completeness-badge").textContent = stats.completeness_status;
  el("stat-problems").textContent = stats.total_problems;
  el("stat-submissions").textContent = stats.total_submissions;
  el("stat-accepted").textContent = stats.accepted_count;
  el("stat-missing").textContent = stats.missing_source_code_count;

  renderPills("lang-pills", Object.entries(stats.by_language));
  renderPills("diff-pills", Object.entries(stats.by_difficulty));
  renderPills("status-pills", Object.entries(stats.by_status));

  const langSelect = el("lang-filter");
  const prevLang = langSelect.value;
  langSelect.innerHTML = '<option value="all">All languages</option>';
  for (const lang of Object.keys(stats.by_language)) {
    const opt = document.createElement("option");
    opt.value = lang.toLowerCase().replace("++", "pp").replace("#", "sharp");
    if (lang.toLowerCase() === "c++") opt.value = "cpp";
    if (lang.toLowerCase() === "c#") opt.value = "csharp";
    if (lang.toLowerCase() === "go") opt.value = "golang";
    opt.textContent = lang;
    langSelect.appendChild(opt);
  }
  langSelect.value = prevLang || "all";
}

function diffClass(diff) {
  if (!diff) return "";
  const d = diff.toLowerCase();
  if (d === "easy") return "diff-easy";
  if (d === "medium") return "diff-medium";
  if (d === "hard") return "diff-hard";
  return "";
}

async function loadSubmissions() {
  const params = new URLSearchParams({
    status: el("status-filter").value,
    language: el("lang-filter").value,
    difficulty: el("diff-filter").value,
    search: el("search-input").value.trim(),
    limit: "150",
  });

  const data = await fetchJson(`/api/submissions?${params.toString()}`);
  const tbody = el("submissions-body");
  tbody.innerHTML = "";

  if (!data.submissions.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="muted center">No matching submissions in archive yet.</td></tr>';
    return;
  }

  for (const sub of data.submissions) {
    const tr = document.createElement("tr");
    tr.addEventListener("click", () => openSubmission(sub.submission_id));

    const statusCls = sub.status === "Accepted" ? "status-accepted" : "status-other";
    const perf = [sub.runtime, sub.memory].filter(Boolean).join(" / ") || "-";
    const dateText = sub.submitted_at ? sub.submitted_at.replace("T", " ").replace("Z", "") : "-";
    const label = sub.problem_id ? `${sub.problem_id}. ${sub.title}` : sub.title;

    tr.innerHTML = `
      <td>#${sub.submission_id}</td>
      <td>${escapeHtml(label)}</td>
      <td class="${diffClass(sub.difficulty)}">${escapeHtml(sub.difficulty || "-")}</td>
      <td><span class="${statusCls}">${escapeHtml(sub.status)}</span></td>
      <td>${escapeHtml(sub.language)}</td>
      <td>${escapeHtml(perf)}</td>
      <td>${escapeHtml(dateText)}</td>
    `;
    tbody.appendChild(tr);
  }
}

async function openSubmission(id) {
  const sub = await fetchJson(`/api/submissions/${encodeURIComponent(id)}`);
  el("drawer-title").textContent = sub.problem_id ? `${sub.problem_id}. ${sub.title}` : sub.title;
  el("drawer-meta").textContent =
    `#${sub.submission_id} • ${sub.status} • ${sub.language} • ` +
    `Runtime: ${sub.runtime || "-"} • Memory: ${sub.memory || "-"}`;
  el("drawer-link").href = sub.problem_url || "#";

  renderPills("drawer-tags", (sub.tags || []).map((t) => [t, null]));

  if (sub.source_code !== null && sub.source_code !== undefined) {
    currentCode = sub.source_code;
    el("drawer-code").textContent = sub.source_code;
  } else {
    currentCode = "";
    el("drawer-code").textContent = `Source code unavailable (${sub.source_code_status}).`;
  }

  el("code-drawer").classList.remove("hidden");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function refreshAll() {
  await Promise.all([loadStats(), loadSubmissions()]);
}

async function pollJob() {
  const status = await fetchJson("/api/status");
  if (status.job_error) {
    el("job-status").textContent = `Error: ${status.job_error}`;
  } else {
    el("job-status").textContent = status.job_message;
  }

  if (!status.job_running) {
    clearInterval(pollTimer);
    pollTimer = null;
    el("start-export-btn").disabled = false;
    await refreshAll();
  }
}

el("refresh-btn").addEventListener("click", refreshAll);
el("search-input").addEventListener("input", loadSubmissions);
el("status-filter").addEventListener("change", loadSubmissions);
el("lang-filter").addEventListener("change", loadSubmissions);
el("diff-filter").addEventListener("change", loadSubmissions);

el("close-drawer-btn").addEventListener("click", () => {
  el("code-drawer").classList.add("hidden");
});

el("copy-code-btn").addEventListener("click", async () => {
  if (!currentCode) return;
  await navigator.clipboard.writeText(currentCode);
  el("copy-code-btn").textContent = "Copied!";
  setTimeout(() => { el("copy-code-btn").textContent = "Copy Code"; }, 1200);
});

el("open-sync-btn").addEventListener("click", () => {
  el("sync-modal").classList.remove("hidden");
});

el("close-sync-btn").addEventListener("click", () => {
  el("sync-modal").classList.add("hidden");
});

el("sync-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  el("start-export-btn").disabled = true;
  el("job-status").textContent = "Starting...";

  try {
    await fetchJson("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: el("export-mode").value,
        limit: el("export-limit").value ? Number(el("export-limit").value) : null,
        accepted_only: el("export-accepted").checked,
        session_cookie: el("cookie-session").value,
        csrf_token: el("cookie-csrf").value,
      }),
    });
    el("cookie-session").value = "";
    el("cookie-csrf").value = "";
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(pollJob, 1200);
  } catch (err) {
    el("job-status").textContent = `Error: ${err.message}`;
    el("start-export-btn").disabled = false;
  }
});

refreshAll();
