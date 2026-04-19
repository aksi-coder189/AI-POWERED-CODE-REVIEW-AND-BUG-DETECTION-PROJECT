/**
 * CodeScan AI — Frontend SPA
 *
 * Features: JWT auth, multi-page routing, file upload + drag-drop,
 * Chart.js visualisations, bug table, suggestions, project CRUD,
 * history table with score bars, dashboard stats.
 */
"use strict";

// ── State ──────────────────────────────────────────────────────────
const S = {
  token:   localStorage.getItem("csa_token") || null,
  user:    JSON.parse(localStorage.getItem("csa_user") || "null"),
  charts:  {},
  file:    null,
};

// ── Boot ───────────────────────────────────────────────────────────
window.addEventListener("DOMContentLoaded", () => {
  if (S.token) {
    showApp();
  } else {
    showAuth();
  }
});

// ══════════════════════════════════════════════════════════════════
// Auth
// ══════════════════════════════════════════════════════════════════

function showAuth()  { el("authScreen").classList.remove("d-none"); el("appShell").classList.add("d-none"); }
function showApp()   { el("authScreen").classList.add("d-none"); el("appShell").classList.remove("d-none"); applyUser(); initApp(); }
function showLogin()    { el("loginForm").classList.remove("d-none"); el("registerForm").classList.add("d-none"); }
function showRegister() { el("registerForm").classList.remove("d-none"); el("loginForm").classList.add("d-none"); }

function applyUser() {
  if (S.user) el("sidebarUsername").textContent = S.user.username;
}

async function doLogin() {
  const username = val("loginUsername");
  const password = val("loginPassword");

  console.log("Sending login:", username, password); // 👈 add

  const res = await api("/api/auth/login", "POST", { username, password });

  console.log("Response:", res); // 👈 add

  if (!res.ok) {
    console.log("Login failed:", res.data);
    return;
  }

  saveSession(res.data);
  console.log("Token saved:", localStorage.getItem("csa_token")); // 👈 add

  showApp();
}

async function doRegister() {
  const username = val("regUsername");
  const email    = val("regEmail");
  const password = val("regPassword");
  if (!username || !email || !password) return showAuthError("registerError", "All fields required.");
  clearAuthError("registerError");

  const res = await api("/api/auth/register", "POST", { username, email, password });
  if (!res.ok) return showAuthError("registerError", res.data.error || "Registration failed.");

  saveSession(res.data);
  showApp();
}

function doLogout() {
  localStorage.removeItem("csa_token");
  localStorage.removeItem("csa_user");
  S.token = null; S.user = null;
  showAuth();
}

function saveSession(data) {
  S.token = data.access_token;
  S.user  = data.user;
  localStorage.setItem("csa_token", S.token);
  localStorage.setItem("csa_user", JSON.stringify(S.user));
}

function showAuthError(id, msg) { const e = el(id); e.textContent = msg; e.classList.remove("d-none"); }
function clearAuthError(id)     { el(id).classList.add("d-none"); }

// ══════════════════════════════════════════════════════════════════
// Page routing
// ══════════════════════════════════════════════════════════════════

function initApp() {
  showPage("dashboard");
  setupDropzone();
  loadProjects();
}

function showPage(name) {
  document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));

  const page = el(`page-${name}`);
  const nav  = document.querySelector(`[data-page="${name}"]`);
  if (page) page.classList.add("active");
  if (nav)  nav.classList.add("active");

  if (name === "dashboard") loadDashboard();
  if (name === "history")   loadHistory();
  if (name === "projects")  loadProjectsPage();
  if (name === "analyze")   loadProjects();
}

// ══════════════════════════════════════════════════════════════════
// Dashboard
// ══════════════════════════════════════════════════════════════════

async function loadDashboard() {
  const res = await api("/api/dashboard/stats", "GET");
  if (!res.ok) return;

  const d = res.data;
  el("st-analyses").textContent = d.total_analyses;
  el("st-bugs").textContent     = d.total_bugs;
  el("st-resolved").textContent = d.resolved_bugs;
  el("st-score").textContent    = ((d.avg_defect_score || 0) * 100).toFixed(1) + "%";

  drawRiskChart(d.risk_distribution  || {});
  drawBugTypeChart(d.bug_type_distribution || {});
}

function drawRiskChart(dist) {
  const ctx = el("riskChart").getContext("2d");
  if (S.charts.risk) S.charts.risk.destroy();
  S.charts.risk = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: ["Low", "Medium", "High", "Unknown"],
      datasets: [{
        data: [dist.LOW||0, dist.MEDIUM||0, dist.HIGH||0, dist.UNKNOWN||0],
        backgroundColor: ["#22c55e","#f59e0b","#ef4444","#545b70"],
        borderWidth: 0,
        hoverOffset: 4,
      }],
    },
    options: {
      responsive: true,
      cutout: "65%",
      plugins: {
        legend: { position: "bottom", labels: { color: "#8b91a8", font: { size: 12 }, padding: 14 } },
      },
    },
  });
}

function drawBugTypeChart(dist) {
  const entries = Object.entries(dist).sort((a,b) => b[1]-a[1]).slice(0,8);
  const ctx = el("bugTypeChart").getContext("2d");
  if (S.charts.bugType) S.charts.bugType.destroy();
  S.charts.bugType = new Chart(ctx, {
    type: "bar",
    data: {
      labels: entries.map(([k]) => k.replace(/_/g," ")),
      datasets: [{
        data: entries.map(([,v]) => v),
        backgroundColor: "#4f8ef7",
        borderRadius: 4,
      }],
    },
    options: {
      responsive: true,
      indexAxis: "y",
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: "#545b70", precision: 0 }, grid: { color: "#1e2230" } },
        y: { ticks: { color: "#8b91a8", font: { size: 11 } }, grid: { display: false } },
      },
    },
  });
}

// ══════════════════════════════════════════════════════════════════
// Analyse
// ══════════════════════════════════════════════════════════════════

function setupDropzone() {
  const dz  = el("dropzone");
  const inp = el("fileInput");

  inp.addEventListener("change", () => {
    if (inp.files.length) selectFile(inp.files[0]);
  });

  dz.addEventListener("dragover",  e => { e.preventDefault(); dz.classList.add("drag-over"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("drag-over"));
  dz.addEventListener("drop", e => {
    e.preventDefault();
    dz.classList.remove("drag-over");
    if (e.dataTransfer.files.length) selectFile(e.dataTransfer.files[0]);
  });
}

const ALLOWED_EXT = new Set([".py",".cpp",".h",".hpp"]);

function selectFile(file) {
  const ext = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
  if (!ALLOWED_EXT.has(ext)) {
    showAnalyzeError(`Unsupported type "${ext}". Use .py or .cpp`);
    return;
  }
  S.file = file;
  const nameEl = el("selectedName");
  nameEl.textContent = `✓ ${file.name}  (${fmtBytes(file.size)})`;
  nameEl.classList.remove("d-none");
  el("analyzeBtn").disabled = false;
  clearAnalyzeError();
}

async function runAnalysis() {
  if (!S.file) return;

  // 🔥 CRITICAL FIX
  const token = localStorage.getItem("csa_token");

  setAnalyzing(true);
  clearAnalyzeError();

  const fd = new FormData();
  fd.append("file", S.file);

  const pid = el("projSelect").value;
  if (pid) fd.append("project_id", pid);

  try {
    const res = await fetch("/api/analyze", {
      method: "POST",
      body: fd,
      headers: {
        Authorization: `Bearer ${token}`   // ✅ direct token use
      },
    });

    const data = await res.json();
    console.log("RESPONSE:", data); // debug

    if (!res.ok) {
      showAnalyzeError(data.error || "Analysis failed.");
      return;
    }

    renderResults(data);
    loadDashboard();

  } catch (e) {
    showAnalyzeError("Network error");
  } finally {
    setAnalyzing(false);
  }
}

function setAnalyzing(on) {
  el("analyzeSpinner").classList.toggle("d-none", !on);
  el("analyzeBtn").disabled = on;
}

function showAnalyzeError(msg) { const e = el("analyzeError"); e.textContent = msg; e.classList.remove("d-none"); }
function clearAnalyzeError()   { el("analyzeError").classList.add("d-none"); }

function renderResults(data) {
  el("analyzePlaceholder").classList.add("d-none");
  el("resultsPanel").classList.remove("d-none");

  const score = data.defect_score ?? 0;
  const risk  = (data.risk || "UNKNOWN").toUpperCase();
  const m     = data.metrics || {};

  // Score
  el("resScore").textContent = (score * 100).toFixed(1) + "%";
  el("resScore").style.color  = riskColor(score);
  const badge = el("resBadge");
  badge.textContent = risk;
  badge.className   = `risk-badge risk-${risk.toLowerCase()}`;

  // Mini metrics
  el("resLoc").textContent  = m.loc        ?? "—";
  el("resCC").textContent   = m.complexity ?? "—";
  el("resFn").textContent   = m.functions  ?? "—";
  el("resNest").textContent = m.nesting    ?? "—";

  drawMetricsChart(m);
  renderBugs(data.bugs || []);
  renderSuggestions(data.suggestions || []);
}

function drawMetricsChart(m) {
  const ctx = el("metricsChart").getContext("2d");
  if (S.charts.metrics) S.charts.metrics.destroy();
  S.charts.metrics = new Chart(ctx, {
    type: "bar",
    data: {
      labels: ["LOC","Complexity","Functions","Nesting","Avg Params"],
      datasets: [{
        data: [m.loc||0, m.complexity||0, m.functions||0, m.nesting||0, m.avg_params||0],
        backgroundColor: ["#4f8ef7","#f59e0b","#22c55e","#ef4444","#a855f7"],
        borderRadius: 5,
      }],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: "#545b70", font: { size: 11 } }, grid: { display: false } },
        y: { ticks: { color: "#545b70", precision: 0 }, grid: { color: "#1e2230" }, beginAtZero: true },
      },
    },
  });
}

function renderBugs(bugs) {
  const pill = el("bugCountPill");
  pill.textContent = bugs.length;
  pill.style.display = bugs.length ? "inline" : "none";

  const tbody = el("bugsBody");
  tbody.innerHTML = "";

  if (!bugs.length) { el("noBugsMsg").classList.remove("d-none"); return; }
  el("noBugsMsg").classList.add("d-none");

  bugs.forEach(b => {
    const tr = document.createElement("tr");
    tr.innerHTML =
      `<td>${b.line_number||"—"}</td>` +
      `<td>${esc(b.bug_type||"")}</td>` +
      `<td><span class="sev sev-${b.severity}">${b.severity}</span></td>` +
      `<td>${esc(b.description||"")}</td>` +
      `<td>${esc(b.suggestion||"")}</td>`;
    tbody.appendChild(tr);
  });
}

function renderSuggestions(tips) {
  const ul = el("suggList");
  ul.innerHTML = "";
  if (!tips.length) { el("noSuggMsg").classList.remove("d-none"); return; }
  el("noSuggMsg").classList.add("d-none");
  tips.forEach(t => {
    const li = document.createElement("li");
    li.textContent = t;
    ul.appendChild(li);
  });
}

// ══════════════════════════════════════════════════════════════════
// Projects
// ══════════════════════════════════════════════════════════════════

async function loadProjects() {
  const res = await api("/api/projects", "GET");
  if (!res.ok) return;

  const sel = el("projSelect");
  sel.innerHTML = '<option value="">None</option>';
  (res.data || []).forEach(p => {
    const o = document.createElement("option");
    o.value = p.id; o.textContent = p.name;
    sel.appendChild(o);
  });
}

async function loadProjectsPage() {
  const res = await api("/api/projects", "GET");
  const grid = el("projectsGrid");
  grid.innerHTML = "";

  if (!res.ok || !res.data.length) {
    el("noProjects").classList.remove("d-none"); return;
  }
  el("noProjects").classList.add("d-none");

  res.data.forEach(p => {
    const card = document.createElement("div");
    card.className = "project-card";
    card.innerHTML =
      `<div class="proj-name">${esc(p.name)}</div>` +
      `<span class="proj-lang">${esc(p.language)}</span>` +
      `<div class="proj-desc">${esc(p.description || "No description")}</div>` +
      `<div class="proj-footer">
         <span><i class="bi bi-file-earmark"></i> ${p.file_count||0} file${p.file_count!==1?"s":""}</span>
         <button class="btn-ghost" style="font-size:13px;color:#ef4444" onclick="deleteProject(${p.id},event)">
           <i class="bi bi-trash"></i>
         </button>
       </div>`;
    grid.appendChild(card);
  });
}

function showNewProjectModal() { el("newProjModal").classList.remove("d-none"); }
function closeModal()          { el("newProjModal").classList.add("d-none"); }

async function createProject() {
  const name = val("newProjName").trim();
  if (!name) { el("projModalError").textContent = "Name is required."; el("projModalError").classList.remove("d-none"); return; }
  el("projModalError").classList.add("d-none");

  const res = await api("/api/projects", "POST", {
    name, description: val("newProjDesc"), language: el("newProjLang").value,
  });
  if (!res.ok) { el("projModalError").textContent = res.data.error || "Failed."; el("projModalError").classList.remove("d-none"); return; }

  closeModal();
  el("newProjName").value = "";
  el("newProjDesc").value = "";
  loadProjectsPage();
  loadProjects();
}

async function deleteProject(id, e) {
  e.stopPropagation();
  if (!confirm("Delete this project?")) return;
  await api(`/api/projects/${id}`, "DELETE");
  loadProjectsPage();
  loadProjects();
}

// ══════════════════════════════════════════════════════════════════
// History
// ══════════════════════════════════════════════════════════════════

async function loadHistory() {
  const tbody = el("historyBody");
  tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:20px;color:var(--text3)">Loading…</td></tr>`;

  const projRes = await api("/api/projects","GET");
  if (!projRes.ok) return;

  const rows = [];
  for (const p of projRes.data) {
    const fRes = await api(`/api/projects/${p.id}/files`, "GET");
    if (!fRes.ok) continue;
    for (const f of fRes.data) {
      const rRes = await api(`/api/results/${f.id}`, "GET");
      if (!rRes.ok) continue;
      rows.push({ file: f, result: rRes.data });
    }
  }

  tbody.innerHTML = "";
  if (!rows.length) { el("noHistory").classList.remove("d-none"); return; }
  el("noHistory").classList.add("d-none");

  rows.forEach(({file, result}, i) => {
    const score    = result.defect_score ?? 0;
    const risk     = (result.risk_label || "UNKNOWN").toUpperCase();
    const bugCount = (result.bugs || []).length;
    const date     = result.analysis_date ? new Date(result.analysis_date).toLocaleDateString() : "—";
    const pct      = (score * 100).toFixed(1);
    const color    = riskColor(score);

    const tr = document.createElement("tr");
    tr.innerHTML =
      `<td>${i+1}</td>` +
      `<td>${esc(file.file_name||"")}</td>` +
      `<td><span class="proj-lang" style="font-size:11px">${esc(file.language||"")}</span></td>` +
      `<td class="score-bar-cell">
         <div class="score-bar-wrap">
           <div class="score-bar"><div class="score-bar-fill" style="width:${pct}%;background:${color}"></div></div>
           <span style="font-family:var(--font-mono);font-size:12px;color:${color};min-width:38px">${pct}%</span>
         </div>
       </td>` +
      `<td><span class="risk-badge risk-${risk.toLowerCase()}">${risk}</span></td>` +
      `<td style="font-family:var(--font-mono);font-size:12px">${bugCount}</td>` +
      `<td style="color:var(--text3)">${date}</td>` +
      `<td>
         <button class="btn-ghost" onclick="viewResult(${result.id})" title="View"><i class="bi bi-eye"></i></button>
       </td>`;
    tbody.appendChild(tr);
  });
}

async function viewResult(id) {
  const res = await api(`/api/results/${id}`, "GET");
  if (!res.ok) return;
  const r = res.data;
  showPage("analyze");
  renderResults({
    defect_score: r.defect_score,
    risk:         r.risk_label,
    metrics: { loc: r.loc_count, complexity: r.complexity_score,
               functions: r.function_count, nesting: r.nesting_depth,
               avg_params: r.avg_params },
    bugs:        r.bugs || [],
    suggestions: r.ai_suggestions || [],
  });
}

// ══════════════════════════════════════════════════════════════════
// API helper
// ══════════════════════════════════════════════════════════════════

async function api(path, method = "GET", body = null) {
  const opts = {
    method,
    headers: {
      "Content-Type":  "application/json",
      ...(S.token ? { Authorization: `Bearer ${S.token}` } : {}),
    },
  };
  if (body) opts.body = JSON.stringify(body);
  try {
    const res  = await fetch(path, opts);
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, data };
  } catch(e) {
    return { ok: false, status: 0, data: { error: "Network error" } };
  }
}

// ══════════════════════════════════════════════════════════════════
// Utilities
// ══════════════════════════════════════════════════════════════════

const el  = id   => document.getElementById(id);
const val = id   => (el(id)?.value || "").trim();
const esc = str  => String(str).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");

function riskColor(score) {
  if (score < 0.35) return "#22c55e";
  if (score < 0.65) return "#f59e0b";
  return "#ef4444";
}

function fmtBytes(b) {
  if (b < 1024)           return b + " B";
  if (b < 1024 * 1024)    return (b/1024).toFixed(1) + " KB";
  return (b/(1024*1024)).toFixed(1) + " MB";
}
