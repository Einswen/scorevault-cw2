"use strict";
/* ScoreVault Studio — a teacher/student practice platform.
   Vanilla JS, hash routing, no build step. */
const API = window.SCOREVAULT_API.origin;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g,
  c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ICONS = {
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  bell: '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="M21 21l-4.35-4.35"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  edit: '<path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/>',
  trash: '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5"/><path d="M12 3v12"/>',
  play: '<polygon points="6 3 20 12 6 21 6 3" fill="currentColor" stroke="none"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  back: '<path d="M19 12H5"/><path d="M12 19l-7-7 7-7"/>',
  x: '<path d="M18 6L6 18M6 6l12 12"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  metro: '<path d="M9 3h6l5 18H4L9 3z"/><path d="M12 15l5-8"/>',
  tune: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
  mic: '<path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><path d="M12 19v4M8 23h8"/>',
  chev: '<path d="M9 18l6-6-6-6"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
};
const icon = (name, cls = "") =>
  `<svg class="ico ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ""}</svg>`;

const state = {
  token: localStorage.getItem("sv.token") || "",
  user: null,
  route: { name: "library", id: null },
  scores: [], score: null, scoreUrl: "", demoUrl: "",
  users: [], bindings: [], assignments: [], submissions: [], notifications: [],
  query: "", instrument: "", level: "",
  tool: null,
  loading: true,
  pendingSubmissionId: null,
};

/* ----------------------------- API ----------------------------- */
const activity = [];
function showActivity() {
  const list = activity.map(e => `<details class="trace-row"><summary><b>${esc(e.method)}</b> /api/${esc(e.path)}
    <span>${esc(e.operation)} · ${e.status}</span></summary>
    <code>${esc(API)}/api/${esc(e.path)}</code>
    ${e.uri ? `<small>Logic Apps · unsigned URI</small><code>${esc(e.uri)}</code>` : ""}
    ${e.run ? `<small>Workflow run</small><code>${esc(e.run)}</code>` : ""}</details>`).join("");
  openModal(`<div class="panel"><h2 id="modal-title">API activity</h2><p class="muted small">Recent score requests in this tab · Azure Functions</p><div class="trace-list">${list || "Open the library to start."}</div><button class="btn" data-action="close-modal">Close</button></div>`);
}
async function api(path, { method = "GET", body = null, auth = true } = {}) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  if (auth && state.token) headers.Authorization = "Bearer " + state.token;
  let res;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      res = await fetch(`${API}/api/${path}`, {
        method, headers, cache: "no-store",
        body: body ? JSON.stringify(body) : undefined,
        signal: AbortSignal.timeout(180000),
      });
      break;
    } catch (err) {
      if (attempt === 0 && method === "GET") { await new Promise(r => setTimeout(r, 900)); continue; }
      throw new Error("Cannot reach the studio. Check your connection and try again.");
    }
  }
  let data = null;
  if (res.status !== 204) { try { data = await res.json(); } catch { /* ignore */ } }
  if (/^(scores|translate)(\/|$)/.test(path)) {
    const trace = data?.trace || {};
    const uri = (trace.uri || res.headers.get("X-Workflow-Uri") || "").split("?")[0];
    const run = trace.run || res.headers.get("X-Workflow-Run") || "";
    const operation = method === "DELETE" ? "DIA" : trace.operation || (path === "translate" ? "Translator" : "");
    activity.unshift({method, path, status:res.status, uri, run, operation});
    activity.length = Math.min(50, activity.length);
  }
  if (!res.ok) {
    const err = new Error((data && data.error) || `Request failed (${res.status}).`);
    err.status = res.status;
    throw err;
  }
  return data || {};
}

function toast(message, isError = false) {
  const box = $("#toasts");
  const node = document.createElement("div");
  node.className = "toast" + (isError ? " error" : "");
  node.textContent = message;
  box.appendChild(node);
  setTimeout(() => node.remove(), 4200);
}

/* ----------------------------- helpers ----------------------------- */
const initials = name => String(name || "?").trim().split(/\s+/).map(w => w[0]).slice(0, 2).join("").toUpperCase() || "?";
const roleLabel = r => ({ teacher: "Teacher", student: "Student", admin: "Administrator" }[r] || r || "Guest");
const LEVEL_WORDS = { 1: "Starter", 2: "Easy", 3: "Intermediate", 4: "Advanced", 5: "Concert" };
function dots(level) {
  const n = Number(level) || 0;
  return `<span class="dots" aria-label="Level ${n || "unspecified"}">${[1, 2, 3, 4, 5].map(i => `<i class="${i <= n ? "on" : ""}"></i>`).join("")}</span>`;
}
function utcTime(value) {
  const s = String(value || "");
  if (!s) return NaN;
  const normal = /[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + "Z";
  return new Date(normal).getTime();
}
function timeAgo(iso) {
  if (!iso) return "";
  const t = utcTime(iso);
  if (Number.isNaN(t)) return "";
  const s = Math.max(0, (Date.now() - t) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return Math.round(s / 60) + "m ago";
  if (s < 86400) return Math.round(s / 3600) + "h ago";
  if (s < 604800) return Math.round(s / 86400) + "d ago";
  return new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}
function dueLabel(due) {
  if (!due) return "";
  const t = new Date(due + "T23:59:59").getTime();
  if (Number.isNaN(t)) return due;
  const left = Math.ceil((t - Date.now()) / 86400000);
  if (left < 0) return "Past due · " + due;
  if (left === 0) return "Due today";
  return "Due " + new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}
function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = () => reject(new Error("Could not read that file."));
    reader.readAsDataURL(file);
  });
}
function go(path) { location.hash = "#/" + path; }
function parseHash() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [name = "library", id] = raw.split("/");
  return { name: name || "library", id: id ? Number(id) : null };
}
const isTeacher = () => state.user && state.user.role === "teacher";
const isAdmin = () => state.user && state.user.role === "admin";
const isStudent = () => state.user && state.user.role === "student";
function canManage(score) {
  if (!state.user) return false;
  return score.owner_id === state.user.id || (isAdmin() && score.score_access === "PUBLIC");
}

/* ----------------------------- modal ----------------------------- */
const modal = document.getElementById("modal");
function openModal(html) { modal.innerHTML = html; if (!modal.open) modal.showModal(); }
function closeModal() { if (modal.open) modal.close(); modal.innerHTML = ""; }
modal.addEventListener("click", e => { if (e.target === modal) closeModal(); });
modal.addEventListener("close", () => { modal.innerHTML = ""; });

/* ----------------------------- notifications ----------------------------- */
async function loadNotifications() {
  if (!state.user) { state.notifications = []; return; }
  try { state.notifications = (await api("teaching/notifications")).value || []; }
  catch { state.notifications = []; }
}
const unreadCount = () => state.notifications.filter(n => !n.read).length;

/* ----------------------------- chrome ----------------------------- */
function navLink(name, label, iconName, href, badge = 0) {
  const active = state.route.name === name;
  return `<a href="${href}" class="${active ? "active" : ""}" ${active ? 'aria-current="page"' : ""}>
    ${icon(iconName)}<span class="nav-label">${label}</span>${badge ? `<span class="count">${badge}</span>` : ""}</a>`;
}
function sidebar() {
  const u = state.user;
  const unread = unreadCount();
  const links = [navLink("library", "Library", "book", "#/library")];
  if (u && !isAdmin()) links.push(navLink("studio", "Studio", "users", "#/studio"));
  if (u) links.push(navLink("notifications", "Notifications", "bell", "#/notifications", unread));
  if (isAdmin()) links.push(navLink("admin", "Admin", "shield", "#/admin"));
  return `<aside class="sidebar">
    <a class="brand" href="#/library">
      <span class="brand-mark" aria-hidden="true">♪</span>
      <span class="brand-name">ScoreVault<small>practice together</small></span>
    </a>
    <nav class="nav" aria-label="Main">${links.join("")}</nav>
    <div class="sidebar-foot">
      <button class="link-quiet" data-action="activity">API activity</button>
      ${u ? `<div class="who-card">
          <span class="avatar">${esc(initials(u.name))}</span>
          <div><div class="who-name">${esc(u.name)}</div><div class="who-role">${roleLabel(u.role)}</div></div>
        </div>
        <div style="margin-top:8px"><button class="link-quiet" data-action="signout">Sign out</button></div>`
      : `<p>Sign in to upload scores, join a studio and hand in practice.</p>
        <div class="auth-actions"><button class="btn btn-on-dark" data-action="open-auth">Sign in</button></div>`}
    </div>
  </aside>`;
}
function shell(content, crumb = "") {
  $("#app").innerHTML = `<div class="shell">
    ${sidebar()}
    <div class="main-col">
      <header class="topbar">
        <div class="crumb">${crumb}</div>
        <div class="top-tools">
          <button class="tool-btn ${state.tool === "metronome" ? "active" : ""}" data-action="open-tool" data-tool="metronome">${icon("metro")}<span>Metronome</span></button>
          <button class="tool-btn ${state.tool === "tuner" ? "active" : ""}" data-action="open-tool" data-tool="tuner">${icon("tune")}<span>Tuner</span></button>
        </div>
      </header>
      <main class="content" id="main" tabindex="-1">${content}</main>
    </div>
  </div>`;
  renderTools();
}

/* ----------------------------- library ----------------------------- */
function visibleScores() {
  const q = state.query.trim().toLowerCase();
  return state.scores.filter(s => {
    if (state.instrument && s.instrument !== state.instrument) return false;
    if (state.level && Number(s.difficulty) !== Number(state.level)) return false;
    if (q && ![s.title, s.composer, s.description, s.key_signature].join(" ").toLowerCase().includes(q)) return false;
    return true;
  });
}
function scoreCard(s) {
  const notes = ["♪", "♫", "♩", "♬", "𝄞"];
  const glyph = notes[Number(s.id) % notes.length];
  const cover = `<div class="cover cover-${Number(s.id) % 5}">
    <svg viewBox="0 0 400 150" preserveAspectRatio="none" aria-hidden="true">
      ${[44, 58, 72, 86, 100].map(y => `<line x1="0" y1="${y}" x2="400" y2="${y}" stroke="rgba(40,70,50,.16)" stroke-width="1.3"/>`).join("")}
    </svg>
    <span class="cover-note" aria-hidden="true">${glyph}</span>
    ${s.score_access === "PRIVATE" ? '<span class="pill">Only me</span>' : s.video_verified ? '<span class="pill green">▶ demo</span>' : ""}
  </div>`;
  return `<button class="score-card" data-action="open-score" data-id="${Number(s.id)}" aria-label="Open ${esc(s.title)}">
    ${cover}
    <div class="body">
      <span class="eyebrow">${esc(s.instrument || "Music")}</span>
      <h3>${esc(s.title)}</h3>
      <span class="byline">${esc(s.composer)}</span>
      <div class="meta-row">
        ${s.key_signature ? `<span class="pill">${esc(s.key_signature)}</span>` : ""}
        <span class="pill">${dots(s.difficulty)}<span>${LEVEL_WORDS[Number(s.difficulty)] || ""}</span></span>
      </div>
    </div>
  </button>`;
}
function libraryList() {
  const list = visibleScores();
  const grid = $("#score-grid");
  if (grid) grid.innerHTML = list.map(scoreCard).join("") || `<div class="empty">No scores match that search yet.</div>`;
  const c = $("#count"); if (c) c.textContent = `${list.length} of ${state.scores.length} score${state.scores.length === 1 ? "" : "s"}`;
}
function viewLibrary() {
  const instruments = [...new Set(state.scores.map(s => s.instrument).filter(Boolean))].sort();
  const u = state.user;
  const cta = u
    ? `<button class="btn big" data-action="new-score">${icon("plus")} Upload a score</button>`
    : `<button class="btn big" data-action="open-auth">Sign in or create an account</button>`;
  const cards = state.scores.length ? state.scores.map(scoreCard).join("") : `<div class="empty">The library is empty. Upload the first staff score.</div>`;
  const html = `
  <section class="hero">
    <div>
      <span class="eyebrow">A shared practice room</span>
      <h1>Practice together.</h1>
      <p class="lead">Staff scores, demonstration videos and your teacher's notes — one calm place for the whole lesson.</p>
      <div class="hero-actions">${cta}${u ? `<a class="btn ghost big" href="${isAdmin() ? "#/admin" : "#/studio"}">${isTeacher() ? "Open your studio" : isStudent() ? "Your assignments" : "Admin desk"}</a>` : ""}</div>
    </div>
    <aside class="hero-panel">
      <strong>${state.scores.length} piece${state.scores.length === 1 ? "" : "s"} in the library</strong>
      <span class="muted small">made for teachers and their students</span>
      <ul>
        <li>${icon("file")} Five-line staff notation only</li>
        <li>${icon("play")} Watch the teacher's demonstration</li>
        <li>${icon("edit")} Receive notes and upload your performance</li>
        <li>${icon("metro")} Metronome &amp; tuner built in</li>
      </ul>
    </aside>
  </section>
  <div class="section-head"><h2>The library</h2><span class="muted small" id="count"></span></div>
  <div class="filters">
    <div class="search">${icon("search")}<input id="search" type="search" placeholder="Search a title, composer or key…" value="${esc(state.query)}" aria-label="Search scores"></div>
    <div class="chips" role="group" aria-label="Filter by instrument">
      <button class="chip ${state.instrument === "" ? "on" : ""}" data-action="filter-instrument" data-v="">All instruments</button>
      ${instruments.map(i => `<button class="chip ${state.instrument === i ? "on" : ""}" data-action="filter-instrument" data-v="${esc(i)}">${esc(i)}</button>`).join("")}
    </div>
    <select id="level-filter" class="plain" style="width:auto" aria-label="Filter by level">
      <option value="">All levels</option>${[1, 2, 3, 4, 5].map(n => `<option value="${n}" ${String(n) === state.level ? "selected" : ""}>${LEVEL_WORDS[n]}</option>`).join("")}
    </select>
  </div>
  <div class="score-grid" id="score-grid">${cards}</div>
  <p class="muted small" style="margin-top:26px">Sample editions from Wikimedia Commons and Mutopia. See each score for attribution.</p>`;
  shell(html, `<strong>Library</strong> · shared staff scores`);
  libraryList();
}

/* ----------------------------- score detail ----------------------------- */
async function viewScore() {
  const id = state.route.id;
  state.score = null; state.scoreUrl = ""; state.demoUrl = "";
  shell(`<div class="empty">Opening the score…</div>`, `Library · score`);
  try {
    const s = await api(`scores/${id}`);
    state.score = s;
    if (s.score_verified) { try { state.scoreUrl = (await api(`scores/${id}/score`)).url || ""; } catch { state.scoreUrl = ""; } }
    if (s.video_verified) { try { state.demoUrl = (await api(`scores/${id}/video`)).url || ""; } catch { state.demoUrl = ""; } }
    if (isTeacher()) {
      try { state.bindings = (await api("teaching/bindings")).value || []; } catch { state.bindings = []; }
    }
    renderScore();
  } catch (err) {
    shell(`<div class="empty">${esc(err.message)} <br><br><a class="btn ghost" href="#/library">Back to the library</a></div>`, "Library · missing");
  }
}
const editions = {
  "e055eb60aa9c94829f9713016d3a06e34b3c8a98923781470778210b7e8e4622": [
    "Stanisław Ubermanowicz",
    "https://commons.wikimedia.org/wiki/File:Ave_Maria_F.Schubert_C_major.pdf",
    "https://commons.wikimedia.org/wiki/File:Ave_Maria_F.Schubert_C_major.webm",
    true
  ],
  "d75bda4069a8e9c0244a22f321b5c9721367d814d6d7c6452a279b4bd77ab0f6": [
    "Stanisław Ubermanowicz",
    "https://commons.wikimedia.org/wiki/File:Ogrodzie_Oliwny_E_minor.pdf",
    "https://commons.wikimedia.org/wiki/File:Ogrodzie_Oliwny_E_minor.webm",
    true
  ],
  "50c450e8c1ee68883b604549d1c7f05a79e98275c3c8b1901730a5139d1e1d43": [
    "Mutopia Project · KasraR",
    "https://www.ibiblio.org/pub/multimedia/mutopia/BachJS/BWVAnh113/anna-magdalena-03/anna-magdalena-03-a4.pdf",
    "https://commons.wikimedia.org/wiki/File:Minuet-in-F-major-BWV-Anh113.ogv",
    false
  ],
  "509ee7a96863b4e364478381e17919fd3d55418aadeca9be2a56cd96c11b4cd3": [
    "Mutopia Project · KasraR",
    "https://www.ibiblio.org/pub/multimedia/mutopia/BachJS/BWVAnh115/anna-magdalena-05/anna-magdalena-05-a4.pdf",
    "https://commons.wikimedia.org/wiki/File:Minuet-G-minor-BWV-Anh-115.ogv",
    false
  ],
  "0c56cc9f0850d41c03539e17d44fe8f2fc76831ac12f98fb015d7f50c4d13d85": [
    "Mutopia Project · KasraR",
    "https://www.ibiblio.org/pub/multimedia/mutopia/BachJS/BWVAnh116/anna-magdalena-07/anna-magdalena-07-a4.pdf",
    "https://commons.wikimedia.org/wiki/File:Minuet-G-Major-BWV-Anh116.ogv",
    false
  ],
  "d307f25882a0dfe45fc25ed6c9fc830ac38ddf8e71487e43f4b76c435f333452": [
    "Mutopia Project · KasraR",
    "https://www.ibiblio.org/pub/multimedia/mutopia/BachJS/BWVAnh126/anna-magdalena-22/anna-magdalena-22-a4.pdf",
    "https://commons.wikimedia.org/wiki/File:Musette-D-Major-BWV-Anh126.ogv",
    false
  ],
  "9999cf8f4cc1840bd5c53ef36108c78363d6566bd99619d4f33c16a7a30dd6d6": [
    "Petzold · ed. Waldersee · KasraR",
    "https://commons.wikimedia.org/wiki/File:IMSLP532968-PMLP357193-Pezold-BWV114a.pdf",
    "https://commons.wikimedia.org/wiki/File:Minuet-G-Major-BWV-Anh-114.ogv",
    false
  ]
};
function credits(s) {
  const edition = editions[s.score_sha256];
  if (!edition) return "";
  const [by, score, demo, attribution] = edition;
  const link = (url, label) => `<a href="${url}" rel="noopener noreferrer" target="_blank">${label}</a>`;
  return `<div class="rights">${esc(by)}<br>${link(score,"Edition")}${s.video_verified ? " · " + link(demo,"Reference performance") : ""}
    · ${attribution ? link("https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0") + " · unchanged" : "Public domain · video converted to MP4"}</div>`;
}
function renderScore() {
  const s = state.score;
  if (!s) return;
  const isPdf = /\.pdf$/i.test(s.score_file_name || "");
  let viewer = '<div class="hint">The score file is not available yet.</div>';
  if (state.scoreUrl) viewer = isPdf
    ? `<iframe title="Staff score — ${esc(s.title)}" src="${esc(state.scoreUrl)}"></iframe>`
    : `<img alt="Staff score — ${esc(s.title)}" src="${esc(state.scoreUrl)}">`;
  const manage = canManage(s);
  const actions = [];
  if (isTeacher() && s.score_access === "PUBLIC") actions.push(`<button class="btn" data-action="assign" data-id="${Number(s.id)}">${icon("plus")} Assign as homework</button>`);
  if (manage) actions.push(`<button class="btn ghost" data-action="edit-score" data-id="${Number(s.id)}">${icon("edit")} Edit</button>`);
  if (manage) actions.push(`<button class="btn ghost" data-action="delete-score" data-id="${Number(s.id)}">${icon("trash")} Delete</button>`);
  const owner = state.user && state.user.id === s.owner_id;
  if (owner) actions.push(`<button class="btn ghost" data-action="verify" data-id="${s.id}">Verify files</button>`);
  const video = state.demoUrl
    ? `<div class="panel"><div class="panel-label">Demonstration video</div><video class="demo-video" controls preload="metadata" src="${esc(state.demoUrl)}"></video><p class="muted small" style="margin-top:8px">${esc(s.video_file_name || "Teacher demonstration")}</p></div>`
    : `<div class="panel"><div class="panel-label">Demonstration video</div><p class="muted">No demonstration video has been uploaded for this score yet.</p>${owner && !s.video_file_name ? `<button class="btn ghost small" data-action="add-demo" data-id="${Number(s.id)}">${icon("upload")} Add a demonstration video</button>` : ""}</div>`;
  const html = `
    <a class="back" href="#/library">${icon("back")} Back to the library</a>
    <div class="detail-head">
      <div class="grow">
        <span class="eyebrow">${esc(s.instrument || "Music")} · ${esc(LEVEL_WORDS[Number(s.difficulty)] || "All levels")}</span>
        <h1>${esc(s.title)}</h1>
        <div class="composer">${esc(s.composer)}</div>
        <div class="detail-actions">
          ${s.key_signature ? `<span class="pill">${esc(s.key_signature)}</span>` : ""}
          ${s.genre ? `<span class="pill">${esc(s.genre)}</span>` : ""}
          <span class="pill">${dots(s.difficulty)}</span>
          ${s.video_verified ? '<span class="pill green">Demo video</span>' : ""}
        </div>
        <div class="detail-actions">${actions.join("")}</div>
      </div>
    </div>
    <div class="detail-layout">
      <div>
        <div class="panel" style="padding:12px"><div class="viewer">${viewer}</div></div>
      </div>
      <div>
        <div class="panel">
          <div class="panel-label">About this piece</div>
          <div class="note-body">${esc(s.description || "No notes from the uploader yet.")}</div>
          <div class="detail-actions" style="margin-top:10px">
            <select id="translate-lang" class="plain" style="width:auto" aria-label="Translation language">
              <option value="zh-Hans">简体中文</option><option value="fr">Français</option><option value="es">Español</option><option value="en">English</option>
            </select>
            <button class="btn ghost small" data-action="translate-notes" data-id="${Number(s.id)}" ${s.description ? "" : "disabled"}>${icon("link")} Translate notes</button>
          </div>
          <div id="translation" class="annotation" hidden style="margin-top:10px"></div>
          <hr class="divider">
          <div class="rights">${esc(s.license_type || "").replace("_", " ").toLowerCase()} · ${esc(s.score_access === "PUBLIC" ? "visible to everyone" : "restricted")}<br>${esc(s.score_evidence || "")}</div>${credits(s)}
        </div>
        ${video}
        <div class="panel">
          <div class="panel-label">Shared by</div>
          <div class="person-row" style="border:0;padding:0">
            <span class="avatar">${esc(initials(state.user && state.user.id === s.owner_id ? state.user.name : (s.owner_id ? "Member " + s.owner_id : "Studio")))}</span>
            <div class="grow"><div class="name">${state.user && state.user.id === s.owner_id ? esc(state.user.name) : (s.owner_id ? "ScoreVault member #" + s.owner_id : "ScoreVault Studio")}</div><div class="sub">uploaded ${timeAgo(s.created_at)}</div></div>
          </div>
        </div>
      </div>
    </div>`;
  shell(html, `Library · <strong>${esc(s.title)}</strong>`);
}

/* ----------------------------- upload / edit score ----------------------------- */
function scoreFormModal(existing) {
  const s = existing || {};
  const moderator = existing && state.user && state.user.id !== s.owner_id;
  openModal(`<form id="score-form" data-edit-id="${s.id || ""}" class="modal-form" novalidate>
    <div class="modal-head"><h2 id="modal-title">${existing ? "Edit score" : "Upload a staff score"}</h2><button type="button" class="close-btn" data-action="close-modal" aria-label="Close">×</button></div>
    <div class="modal-body">
      <div class="grid-2">
        <label class="field"><span>Title *</span><input class="plain" name="title" required maxlength="200" value="${esc(s.title || "")}"></label>
        <label class="field"><span>Composer *</span><input class="plain" name="composer" required maxlength="200" value="${esc(s.composer || "")}"></label>
        <label class="field"><span>Instrument</span><input class="plain" name="instrument" list="instrument-list" value="${esc(s.instrument || "Piano")}" maxlength="100"></label>
        <datalist id="instrument-list"><option>Piano</option><option>Violin</option><option>Guitar</option><option>Flute</option><option>Viola</option><option>Cello</option><option>Voice</option></datalist>
        <label class="field"><span>Level</span><select class="plain" name="difficulty">${[["", "Not set"], [1, "1 · Starter"], [2, "2 · Easy"], [3, "3 · Intermediate"], [4, "4 · Advanced"], [5, "5 · Concert"]].map(([v, l]) => `<option value="${v}" ${String(v) === String(s.difficulty ?? "") ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label class="field"><span>Key signature</span><input class="plain" name="key_signature" maxlength="20" placeholder="e.g. C major" value="${esc(s.key_signature || "")}"></label>
        <label class="field"><span>Genre</span><input class="plain" name="genre" maxlength="100" placeholder="Classical, folk…" value="${esc(s.genre || "")}"></label>
      </div>
      <label class="field" style="margin-top:14px"><span>Practice notes</span><textarea class="plain" name="description" maxlength="1000" rows="3">${esc(s.description || "")}</textarea></label>
      ${existing ? "" : `<div class="grid-2" style="margin-top:14px">
        <label class="field"><span>Staff score file * (PDF or image)</span><div class="file-drop"><input id="score-file" type="file" accept=".pdf,.png,.jpg,.jpeg,.musicxml,.xml,.mid,.midi" required></div></label>
        <label class="field"><span>Demo video (optional, MP4 or WebM)</span><div class="file-drop"><input id="video-file" type="file" accept="video/mp4,video/webm"></div></label>
      </div>`}
      <div class="grid-2" style="margin-top:14px">
        <label class="field"><span>Rights basis</span><select class="plain" name="license_type">
          ${[["ORIGINAL", "Original work"], ["PUBLIC_DOMAIN", "Public domain"], ["LICENSED", "Licensed by the creator"]].map(([v, l]) => `<option value="${v}" ${s.license_type === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label class="field"><span>Who can see this score?</span><select class="plain" name="score_access" ${moderator ? "disabled" : ""}>
          <option value="PUBLIC" ${s.score_access !== "PRIVATE" ? "selected" : ""}>Public · anyone</option>
          <option value="PRIVATE" ${s.score_access === "PRIVATE" ? "selected" : ""}>Private · only me</option></select></label>
      </div>
      <label class="field" style="margin-top:12px"><span>Rights reference *</span><input class="plain" name="score_evidence" required maxlength="200" placeholder="Creator, source link or permission note" value="${esc(s.score_evidence || "")}"></label>
      ${!existing || (s.video_file_name && !moderator) ? `<div id="video-rights" ${existing ? "" : "hidden"}><div class="grid-2" style="margin-top:12px">
        <label class="field"><span>Video rights basis</span><select class="plain" name="video_license"><option value="ORIGINAL">Original recording</option><option value="PUBLIC_DOMAIN">Public domain</option><option value="LICENSED">Licensed</option></select></label>
        <label class="field"><span>Who can play the video?</span><select class="plain" name="video_access"><option value="PUBLIC">Public · anyone</option><option value="PRIVATE">Private · only me</option></select></label>
        <label class="field" style="grid-column:1/-1"><span>Video rights reference *</span><input class="plain" name="video_evidence" maxlength="200" value="${esc(s.video_evidence || "")}" placeholder="Creator and source or permission"></label>
      </div></div>` : ""}
      <p class="form-error" id="score-error" role="alert"></p>
    </div>
    <div class="modal-foot"><button type="button" class="btn ghost" data-action="close-modal">Cancel</button><button class="btn" type="submit" id="score-submit">${existing ? "Save changes" : "Publish score"}</button></div>
  </form>`);
  const form = $("#score-form");
  if (form.elements.video_access) {
    form.elements.video_access.value = s.video_access || "PUBLIC";
    form.elements.video_license.value = s.video_license || "ORIGINAL";
    const sync = () => {
      const hidden = form.elements.score_access.value === "PRIVATE";
      if (hidden) form.elements.video_access.value = "PRIVATE";
      form.elements.video_access.disabled = hidden;
    };
    form.elements.score_access.addEventListener("change", sync);
    sync();
  }
  $("#video-file") && $("#video-file").addEventListener("change", toggleVideoRights);
}
function toggleVideoRights() {
  const f = $("#video-file");
  const box = $("#video-rights");
  if (!f || !box) return;
  box.hidden = !f.files.length;
}
async function submitScoreForm(form) {
  const data = Object.fromEntries([...new FormData(form)].map(([k, v]) => [k, String(v).trim()]));
  data.difficulty = data.difficulty ? Number(data.difficulty) : null;
  if (data.difficulty == null) delete data.difficulty;
  const err = $("#score-error"); err.textContent = "";
  const editing = form.dataset.editId ? { id: Number(form.dataset.editId) } : null;
  data.score_access = form.elements.score_access.value;
  if (form.elements.video_access) data.video_access = form.elements.video_access.value;
  const btn = $("#score-submit"); btn.disabled = true;
  try {
    if (editing) {
      await api(`scores/${editing.id}`, { method: "PUT", body: data });
      closeModal(); toast("Score updated."); await route();
    } else {
      const file = $("#score-file").files[0];
      if (!file) throw new Error("Choose a staff score file (PDF or image).");
      if (file.size > 6 * 1024 * 1024) throw new Error("The score file must be 6 MB or smaller.");
      const video = $("#video-file").files[0];
      if (video && !data.video_evidence) throw new Error("Add the video rights reference.");
      if (video && video.size > 12 * 1024 * 1024) throw new Error("The demo video must be 12 MB or smaller.");
      const payload = { ...data, file_name: file.name, file_content: await fileToBase64(file) };
      const created = await api("scores", { method: "POST", body: payload });
      if (video) {
        try { await api(`scores/${created.id}/video`, { method: "POST", body: {
          video_license: data.video_license || "ORIGINAL", video_access: data.video_access || "PUBLIC",
          video_evidence: data.video_evidence || "", file_name: video.name, file_content: await fileToBase64(video) } }); }
        catch (error) {
          closeModal(); go("score/" + created.id);
          toast("Score saved. Check the video before retrying. " + error.message, true); return;
        }
      }
      closeModal(); toast("Score published to the library."); go("score/" + created.id);
    }
  } catch (e) { err.textContent = e.message; btn.disabled = false; }
}
function addDemoModal(scoreId) {
  openModal(`<form id="demo-form">
    <div class="modal-head"><h2>Add a demonstration video</h2><button type="button" class="close-btn" data-action="close-modal">×</button></div>
    <div class="modal-body">
      <label class="field"><span>Video file (MP4 or WebM, up to 12 MB) *</span><div class="file-drop"><input id="demo-file" type="file" accept="video/mp4,video/webm" required></div></label>
      <div class="grid-2" style="margin-top:14px">
        <label class="field"><span>Rights basis</span><select class="plain" name="video_license"><option value="ORIGINAL">Original recording</option><option value="PUBLIC_DOMAIN">Public domain</option><option value="LICENSED">Licensed</option></select></label>
        <label class="field"><span>Audience</span><select class="plain" name="video_access"><option value="PUBLIC">Public · anyone</option><option value="PRIVATE">Private · only me</option></select></label>
      </div>
      <label class="field" style="margin-top:12px"><span>Video rights reference *</span><input class="plain" name="video_evidence" required maxlength="200" placeholder="Source or permission note"></label>
      <p class="form-error" id="demo-error" role="alert"></p>
    </div>
    <div class="modal-foot"><button type="button" class="btn ghost" data-action="close-modal">Cancel</button><button class="btn" type="submit">Upload demo</button></div>
  </form>`);
  if (state.score?.score_access === "PRIVATE") {
    const audience = $("#demo-form").elements.video_access;
    audience.value = "PRIVATE"; audience.disabled = true;
  }
  $("#demo-form").addEventListener("submit", async ev => {
    ev.preventDefault();
    const f = $("#demo-file").files[0];
    const err = $("#demo-error"); err.textContent = "";
    if (!f) { err.textContent = "Choose a video file."; return; }
    if (f.size > 12 * 1024 * 1024) { err.textContent = "The video must be 12 MB or smaller."; return; }
    try {
      const body = Object.fromEntries([...new FormData(ev.target)].map(([k, v]) => [k, String(v).trim()]));
      await api(`scores/${scoreId}/video`, { method: "POST", body: { ...body, file_name: f.name, file_content: await fileToBase64(f) } });
      closeModal(); toast("Demonstration uploaded."); await viewScore();
    } catch (e) { err.textContent = e.message; }
  });
}

/* ----------------------------- assign homework ----------------------------- */
async function openAssignModal(scoreId) {
  let bindings;
  try { bindings = (await api("teaching/bindings")).value || []; } catch (e) { toast(e.message, true); return; }
  const students = bindings.filter(b => b.status === "active");
  if (!students.length) {
    toast("Connect a student first — share your email address and ask them to join your studio.", true);
    return;
  }
  openModal(`<form id="assign-form">
    <div class="modal-head"><h2>Assign homework</h2><button type="button" class="close-btn" data-action="close-modal">×</button></div>
    <div class="modal-body">
      <label class="field"><span>Student *</span><select class="plain" name="student_id" required>${students.map(b => `<option value="${b.owner_id}">${esc(b.student_name)}</option>`).join("")}</select></label>
      <label class="field" style="margin-top:12px"><span>Annotation for the student *</span><textarea class="plain" name="annotation" required maxlength="2000" rows="4" placeholder="e.g. Practise bars 1–8 slowly at ♩=60. Keep the left hand quiet under the melody."></textarea></label>
      <label class="field" style="margin-top:12px"><span>Due date (optional)</span><input class="plain" type="date" name="due_at"></label>
      <p class="form-note" style="margin-top:12px">The student will see this in Notifications. The score stays attached to the assignment.</p>
      <p class="form-error" id="assign-error" role="alert"></p>
    </div>
    <div class="modal-foot"><button type="button" class="btn ghost" data-action="close-modal">Cancel</button><button class="btn" type="submit">Send assignment</button></div>
  </form>`);
  $("#assign-form").addEventListener("submit", async ev => {
    ev.preventDefault();
    const err = $("#assign-error"); err.textContent = "";
    const data = Object.fromEntries([...new FormData(ev.target)].map(([k, v]) => [k, String(v).trim()]));
    try {
      await api("teaching/assignments", { method: "POST", body: { ...data, student_id: Number(data.student_id), score_id: Number(scoreId) } });
      closeModal(); toast("Homework assigned — the student has been notified."); await loadNotifications();
      if (state.route.name === "studio") await viewStudio();
    } catch (e) { err.textContent = e.message; }
  });
}

/* ----------------------------- studio ----------------------------- */
async function viewStudio() {
  if (!state.user) { go("library"); return; }
  if (state.user.role === "admin") { go("admin"); return; }
  shell(`<div class="empty">Opening your studio…</div>`, "Studio");
  try {
    const [b, a, s] = await Promise.all([
      api("teaching/bindings"), api("teaching/assignments"), api("teaching/submissions"),
    ]);
    state.bindings = b.value || []; state.assignments = a.value || []; state.submissions = s.value || [];

  } catch (e) { shell(`<div class="empty">${esc(e.message)}</div>`, "Studio"); return; }
  if (isTeacher()) renderTeacherStudio(); else renderStudentStudio();
}

function studentName(b) { return b.student_name || (state.users.find(u => u.id === b.owner_id) || {}).name || "Student"; }

function renderTeacherStudio() {
  const pending = state.bindings.filter(b => b.status === "pending");
  const active = state.bindings.filter(b => b.status === "active");
  const mine = state.assignments.filter(a => a.owner_id === state.user.id);
  const byAssignment = id => state.submissions.filter(s => s.assignment_id === id);
  const pendingHtml = pending.length ? pending.map(b => `<div class="person-row">
      <span class="avatar small">${esc(initials(studentName(b)))}</span>
      <div class="grow"><div class="name">${esc(studentName(b))}</div><div class="sub">would like to join your studio</div></div>
      <button class="btn small" data-action="binding-answer" data-id="${b.id}" data-status="active">Accept</button>
      <button class="btn ghost small" data-action="binding-answer" data-id="${b.id}" data-status="declined">Decline</button>
    </div>`).join("") : `<p class="muted small">No requests waiting.</p>`;
  const studentsHtml = active.length ? active.map(b => `<div class="person-row">
      <span class="avatar small">${esc(initials(studentName(b)))}</span>
      <div class="grow"><div class="name">${esc(studentName(b))}</div><div class="sub">linked since ${timeAgo(b.created)}</div></div>
      <button class="btn ghost small" data-action="remove-binding" data-id="${b.id}">Remove</button>
    </div>`).join("") : `<p class="muted small">No students yet. Ask a student to connect with <strong>${esc(state.user.email || "")}</strong>.</p>`;

  const assignHtml = mine.length ? mine.slice().sort((x, y) => y.id - x.id).map(a => {
    const subs = byAssignment(a.id);
    const subHtml = subs.map(s => `<div class="submission">
        <div class="top"><span class="pill green">Submission</span><span class="who">${esc(s.student_name || "")} · ${timeAgo(s.submitted_at)}</span></div>
        ${s.note ? `<div class="excerpt">“${esc(s.note)}”</div>` : ""}
        <button class="btn soft small" data-action="watch-submission" data-id="${s.id}">${icon("play")} Watch the performance</button>
        <div class="video-slot" data-slot="${s.id}"></div>
        ${s.feedback ? `<div class="fb"><strong>Your feedback:</strong> ${esc(s.feedback)}</div>` : `<form class="feedback-form" data-submission="${s.id}" style="margin-top:8px">
            <textarea class="plain" name="feedback" rows="2" maxlength="2000" placeholder="Write a short note for ${esc(s.student_name || "your student")}…" required></textarea>
            <button class="btn small" type="submit" style="margin-top:6px">Send feedback</button></form>`}
      </div>`).join("");
    return `<div class="assign-card">
      <div class="top"><span class="title">${esc(a.score_title || "Score")}</span><span class="pill">${esc(a.status === "reviewed" ? "Reviewed" : a.status === "submitted" ? "Submitted" : "Awaiting")}</span>
        <span class="who" style="margin-left:auto">${esc(a.student_name || "")}</span></div>
      <div class="who">${esc(a.score_composer || "")} ${a.due_at ? " · " + esc(dueLabel(a.due_at)) : ""}</div>
      <div class="excerpt">${esc(a.annotation || "")}</div>
      <div class="foot"><a class="btn ghost small" href="#/score/${a.ref_id}">Open score</a>${subs.length ? "" : `<span class="muted small">No submission yet.</span>`}
        <button class="btn ghost small" data-action="delete-assignment" data-id="${a.id}">Delete</button></div>
      ${subHtml}
    </div>`;
  }).join("") : `<div class="empty">No homework yet. Open a score and press “Assign as homework”.</div>`;

  const html = `
    <div class="hero-small"><div class="grow"><span class="eyebrow">Teacher studio</span><h1>Good to see you, ${esc(state.user.name)}.</h1><p>Share staff scores, leave a note and listen to your students' performances.</p></div>
      <a class="btn" href="#/library">${icon("book")} Browse the library</a></div>
    <div class="two-col">
      <section class="panel"><div class="panel-label">Requests</div><h3>Join requests</h3>${pendingHtml}</section>
      <section class="panel"><div class="panel-label">Your studio</div><h3>Students</h3>${studentsHtml}
        <p class="muted small" style="margin-top:10px">Students connect with your account email: <strong>${esc(state.user.email || "")}</strong></p></section>
    </div>
    <div class="section-head"><h2>Homework you set</h2><span class="muted small">${mine.length} assignment${mine.length === 1 ? "" : "s"}</span></div>
    <div class="stack">${assignHtml}</div>`;
  shell(html, "<strong>Studio</strong> · teacher");
  bindFeedbackForms();
  refreshTeacherBadge();
}
function refreshTeacherBadge() { /* notifications loaded separately */ }

function renderStudentStudio() {
  const active = state.bindings.filter(b => b.status === "active");
  const pending = state.bindings.filter(b => b.status === "pending");
  const teachers = active.map(b => `<div class="person-row">
      <span class="avatar small">${esc(initials(b.teacher_name))}</span>
      <div class="grow"><div class="name">${esc(b.teacher_name)}</div><div class="sub">your teacher</div></div>
      <span class="pill green">Active</span></div>`).join("");
  const pendingT = pending.map(b => `<div class="person-row"><span class="avatar small">${esc(initials(b.teacher_name))}</span><div class="grow"><div class="name">${esc(b.teacher_name)}</div><div class="sub">request sent — waiting for the teacher</div></div><span class="pill gold">Pending</span></div>`).join("");
  const bindBlock = active.length || pending.length ? teachers + pendingT
    : `<form id="bind-form"><label class="field"><span>Your teacher's email</span><input class="plain" name="teacher_email" type="email" required placeholder="teacher@example.com"></label>
        <button class="btn small" type="submit" style="margin-top:10px">Ask to join this teacher</button><p class="form-error" id="bind-error"></p></form>`;
  const mine = state.assignments.slice().sort((a, b) => b.id - a.id);
  const mySubs = state.submissions;
  const assignHtml = mine.length ? mine.map(a => {
    const sub = mySubs.find(s => s.assignment_id === a.id);
    const badge = sub ? (sub.feedback ? "Reviewed" : "Submitted") : "To do";
    const cls = sub ? (sub.feedback ? "green" : "gold") : "";
    return `<div class="assign-card">
      <div class="top"><span class="title">${esc(a.score_title || "Score")}</span><span class="pill ${cls}">${badge}</span><span class="who" style="margin-left:auto">${esc(a.teacher_name || "Teacher")}</span></div>
      <div class="who">${esc(a.score_composer || "")} ${a.due_at ? " · " + esc(dueLabel(a.due_at)) : ""}</div>
      <div class="excerpt">${esc((a.annotation || "").slice(0, 180))}${(a.annotation || "").length > 180 ? "…" : ""}</div>
      <div class="foot"><a class="btn small" href="#/assignment/${a.id}">${sub ? "Open assignment" : "Open & practise"}</a></div>
    </div>`;
  }).join("") : `<div class="empty">No homework yet. Your teacher's assignments will appear here.</div>`;

  const html = `<div class="hero-small"><div class="grow"><span class="eyebrow">Student studio</span><h1>Your practice room.</h1><p>Open a piece, read your teacher's notes and record your performance.</p></div></div>
    <div class="two-col">
      <section class="panel"><div class="panel-label">Your teacher</div><h3>${active.length ? "Connected" : pending.length ? "Waiting for approval" : "Connect to a teacher"}</h3>${active.length || pending.length ? bindBlock : ""}${(!active.length && !pending.length) ? bindBlock : ""}</section>
      <section class="panel"><div class="panel-label">Notifications</div><h3>Latest notes</h3>
        ${state.notifications.length ? state.notifications.slice(0, 3).map(n => `<button class="notify-row" data-action="open-notification" data-id="${n.id}"><span class="notify-dot ${n.read ? "read" : ""}"></span><span><span class="notify-text">${esc(n.text || "")}</span><span class="notify-meta">${timeAgo(n.created_at)}</span></span></button>`).join("") : '<p class="muted small">No notifications yet.</p>'}
        <div style="margin-top:8px"><a class="btn ghost small" href="#/notifications">All notifications</a></div></section>
    </div>
    <div class="section-head"><h2>Your assignments</h2><span class="muted small">${mine.length} total</span></div>
    <div class="stack">${assignHtml}</div>`;
  shell(html, "<strong>Studio</strong> · student");
  const f = $("#bind-form");
  if (f) f.addEventListener("submit", async ev => {
    ev.preventDefault(); const err = $("#bind-error"); err.textContent = "";
    const email = new FormData(ev.target).get("teacher_email");
    try { await api("teaching/bindings", { method: "POST", body: { teacher_email: String(email).trim() } }); toast("Request sent to your teacher."); await viewStudio(); }
    catch (e) { err.textContent = e.message; }
  });
  bindFeedbackForms();
}

async function viewAssignment() {
  if (!state.user) { go("library"); return; }
  shell(`<div class="empty">Opening assignment…</div>`, "Studio · assignment");
  try {
    const a = (await api("teaching/assignments")).value || [];
    state.assignments = a;
    state.assignment = a.find(x => x.id === state.route.id) || null;
    if (!state.assignment) throw new Error("This assignment is not in your list.");
    state.score = await api(`scores/${state.assignment.ref_id}`);
    state.submissions = (await api("teaching/submissions")).value || [];
    state.mySubmission = state.submissions.find(s => s.assignment_id === state.assignment.id) || null;
    if (state.mySubmission) state.mySubmissionUrl = "";
  } catch (e) { shell(`<div class="empty">${esc(e.message)} <br><br><a class="btn ghost" href="#/studio">Back to your studio</a></div>`, "Studio"); return; }
  renderAssignment();
}
function renderAssignment() {
  const a = state.assignment; const s = state.score; const sub = state.mySubmission;
  let subHtml;
  if (sub) {
    const fb = sub.feedback ? `<div class="fb"><strong>Teacher's feedback:</strong> ${esc(sub.feedback)}</div>` : `<p class="muted small">Waiting for your teacher's feedback.</p>`;
    subHtml = `<div class="submission">
        <div class="top"><span class="pill green">Submitted ${timeAgo(sub.submitted_at)}</span><span class="muted small">${esc(sub.file_name || "")}</span></div>
        ${sub.note ? `<div class="excerpt">“${esc(sub.note)}”</div>` : ""}
        <button class="btn soft small" data-action="watch-submission" data-id="${sub.id}" data-student="1">${icon("play")} Watch my performance</button>
        <div class="video-slot" data-slot="${sub.id}"></div>${fb}</div>`;
  } else {
    subHtml = `<form id="submission-form">
      <label class="field"><span>Your performance video * (MP4 or WebM, up to 12 MB)</span><div class="file-drop"><input id="submission-file" type="file" accept="video/mp4,video/webm" required></div></label>
      <label class="field" style="margin-top:12px"><span>A short note for your teacher (optional)</span><textarea class="plain" name="note" maxlength="1000" rows="2" placeholder="e.g. Bars 1–8, slow practice."></textarea></label>
      <p class="form-note">Only you and your teacher can watch this recording.</p>
      <p class="form-error" id="submission-error" role="alert"></p>
      <button class="btn" type="submit" id="submission-submit" style="margin-top:12px">${icon("upload")} Hand in my performance</button>
    </form>`;
  }
  const html = `<a class="back" href="#/studio">${icon("back")} Back to your studio</a>
    <div class="hero-small"><div class="grow">
      <span class="eyebrow">${esc(a.teacher_name || "Teacher")} · ${a.due_at ? esc(dueLabel(a.due_at)) : "no due date"}</span>
      <h1>${esc(s.title)}</h1><p>${esc(s.composer)} · ${esc(s.instrument || "")} ${s.key_signature ? "· " + esc(s.key_signature) : ""}</p>
    </div>
    <a class="btn ghost" href="#/score/${s.id}">${icon("book")} Open the staff score</a></div>
    <div class="detail-layout">
      <section class="panel">
        <div class="panel-label">Your teacher's annotation</div>
        <div class="annotation">${esc(a.annotation || "")}</div>
        <div class="detail-actions">
          <select id="translate-lang" aria-label="Annotation language" class="plain" style="width:auto"><option value="zh-Hans">简体中文</option><option value="es">Español</option><option value="fr">Français</option><option value="en">English</option></select>
          <button class="btn ghost small" data-action="translate-notes" data-kind="assignment" data-id="${a.id}">Translate annotation</button>
        </div>
        <div id="translation" role="status" class="annotation" hidden></div>
        <hr class="divider">
        <h3>Hand in your performance</h3>
        <p class="muted small">Watch the demonstration on the score page, then record yourself playing and upload it here.</p>
        ${subHtml}
      </section>
      <aside class="panel">
        <div class="panel-label">The assignment</div>
        <p><strong>${esc(s.title)}</strong><br><span class="muted">${esc(s.composer)}</span></p>
        <p class="small muted">${esc(s.description || "")}</p>
        <a class="btn soft" href="#/score/${s.id}">${icon("play")} See score &amp; demonstration</a>
      </aside>
    </div>`;
  shell(html, `Studio · <strong>${esc(s.title)}</strong>`);
  const f = $("#submission-form");
  if (f) f.addEventListener("submit", async ev => {
    ev.preventDefault();
    const err = $("#submission-error"); err.textContent = "";
    const file = $("#submission-file").files[0];
    if (!file) { err.textContent = "Choose a video file."; return; }
    if (file.size > 12 * 1024 * 1024) { err.textContent = "The video must be 12 MB or smaller."; return; }
    const btn = $("#submission-submit"); btn.disabled = true;
    try {
      await api("teaching/submissions", { method: "POST", body: { assignment_id: a.id, note: String(new FormData(ev.target).get("note") || "").trim(), file_name: file.name, file_content: await fileToBase64(file) } });
      toast("Performance handed in."); await loadNotifications(); await viewAssignment();
    } catch (e) { err.textContent = e.message; btn.disabled = false; }
  });
}

/* ----------------------------- submissions ----------------------------- */
async function watchSubmission(id, slot, studentView) {
  if (!slot) return;
  slot.innerHTML = `<p class="muted small">Loading video…</p>`;
  try {
    const d = await api(`teaching/submission-video/${id}`);
    const length = d.duration_seconds ? " · " + Number(d.duration_seconds).toFixed(1) + " s" : "";
    const check = d.review === "verified" ? "File verified" : "File check pending";
    slot.innerHTML = `<div class="detail-actions"><span class="pill ${d.review === "verified" ? "green" : ""}">${check}${length}</span><small>${(d.bytes / 1048576).toFixed(1)} MiB</small></div><video class="demo-video" controls preload="metadata" src="${esc(d.url)}"></video><p class="muted small">${esc(d.name || "")}</p>`;
  } catch (e) { slot.innerHTML = `<p class="form-error">${esc(e.message)}</p>`; }
}
function bindFeedbackForms() {
  $$(".feedback-form").forEach(f => f.addEventListener("submit", async ev => {
    ev.preventDefault();
    const textarea = f.querySelector("textarea"); const id = f.dataset.submission;
    const feedback = textarea.value.trim();
    if (!feedback) return;
    try { await api(`teaching/submissions/${id}`, { method: "PUT", body: { feedback } }); toast("Feedback sent."); await loadNotifications(); await viewStudio(); }
    catch (e) { toast(e.message, true); }
  }));
}

/* ----------------------------- notifications ----------------------------- */
async function viewNotifications() {
  if (!state.user) { go("library"); return; }
  shell(`<div class="empty">Loading notifications…</div>`, "Notifications");
  try { state.notifications = (await api("teaching/notifications")).value || []; } catch (e) { shell(`<div class="empty">${esc(e.message)}</div>`, "Notifications"); return; }
  const list = state.notifications.map(n => `<button class="notify-row" data-action="open-notification" data-id="${n.id}">
      <span class="notify-dot ${n.read ? "read" : ""}"></span>
      <span style="flex:1"><span class="notify-text" style="${n.read ? "" : "font-weight:600"}">${esc(n.text || "Notification")}</span><span class="notify-meta">${esc(n.category || "")} · ${timeAgo(n.created_at)}</span></span>
      ${icon("chev")}</button>`).join("");
  const html = `<div class="hero-small"><div class="grow"><span class="eyebrow">Notifications</span><h1>${unreadCount() ? `${unreadCount()} new thing${unreadCount() === 1 ? "" : "s"}` : "You're all caught up"}</h1></div></div>
    <div class="panel" style="padding:10px 22px">${list || '<div class="empty">Nothing here yet — assignments and feedback will land here.</div>'}</div>
    ${unreadCount() ? '<p style="margin-top:14px"><button class="btn ghost small" data-action="mark-all-read">Mark all as read</button></p>' : ""}`;
  shell(html, "<strong>Notifications</strong>");
}
async function openNotification(id) {
  const n = state.notifications.find(x => x.id === id);
  if (!n) return;
  try { if (!n.read) { await api(`teaching/notifications/${id}`, { method: "PUT", body: {} }); n.read = true; } } catch { /* keep moving */ }
  if (n.category === "assignment" && n.ref_id) go("assignment/" + n.ref_id);
  else if (n.category === "feedback" && n.ref_id) {
    const submissions = (await api("teaching/submissions")).value;
    const item = submissions.find(s => s.id === n.ref_id);
    go(item ? "assignment/" + item.assignment_id : "studio");
  }
  else go("studio");
}

/* ----------------------------- admin ----------------------------- */
async function viewAdmin() {
  if (!isAdmin()) { go("library"); return; }
  shell(`<div class="empty">Opening the admin desk…</div>`, "Admin");
  try {
    const [s, u] = await Promise.all([api("scores"), api("teaching/users")]);
    state.scores = s.value || []; state.users = u.value || [];
  } catch (e) { shell(`<div class="empty">${esc(e.message)}</div>`, "Admin"); return; }
  const rows = state.scores.map(s => `<tr>
      <td><strong style="font-family:var(--serif);font-size:16px">${esc(s.title)}</strong><br><span class="muted small">${esc(s.composer)}</span></td>
      <td>${esc(s.instrument || "")}</td>
      <td>${s.owner_id ? esc((state.users.find(u => u.id === s.owner_id) || {}).name || "Member " + s.owner_id) : "Studio"}</td>
      <td>${s.video_verified ? '<span class="pill green">demo</span>' : '<span class="pill">no demo</span>'}</td>
      <td style="white-space:nowrap"><button class="btn ghost small" data-action="edit-score" data-id="${s.id}">Edit</button> <button class="btn ghost small" data-action="delete-score" data-id="${s.id}">Delete</button></td>
    </tr>`).join("");
  const urows = state.users.map(u => `<tr><td>${esc(u.name || "")}</td><td><span class="pill ${u.role === "teacher" ? "gold" : u.role === "admin" ? "red" : "green"}">${roleLabel(u.role)}</span></td><td class="muted small">${esc(u.email || "")}</td></tr>`).join("");
  const html = `<div class="hero-small"><div class="grow"><span class="eyebrow">Administrator</span><h1>Admin desk</h1><p>You can moderate public scores. Private uploads and homework are excluded, and see who has joined.</p></div></div>
    <section class="panel"><div class="panel-label">All scores</div><div class="table-wrap"><table class="data">
      <thead><tr><th>Score</th><th>Instrument</th><th>Owner</th><th>Demo</th><th></th></tr></thead><tbody>${rows || '<tr><td colspan="5">No scores yet.</td></tr>'}</tbody></table></div></section>
    <section class="panel"><div class="panel-label">People</div><div class="table-wrap"><table class="data">
      <thead><tr><th>Name</th><th>Role</th><th>Email</th></tr></thead><tbody>${urows}</tbody></table></div></section>`;
  shell(html, "<strong>Admin desk</strong>");
}

/* ----------------------------- auth modal ----------------------------- */
function openAuth(mode = "login") {
  openModal(`<div class="modal-head"><h2 id="modal-title">Welcome to ScoreVault</h2><button type="button" class="close-btn" data-action="close-modal" aria-label="Close">×</button></div>
    <div class="modal-body">
      <div class="auth-tabs"><button type="button" data-authtab="login" class="${mode === "login" ? "on" : ""}">Sign in</button><button type="button" data-authtab="register" class="${mode === "register" ? "on" : ""}">Create account</button></div>
      <div id="auth-area"></div>
    </div>`);
  renderAuthArea(mode);
  $$("[data-authtab]").forEach(b => b.addEventListener("click", () => { renderAuthArea(b.dataset.authtab); $$("[data-authtab]").forEach(x => x.classList.toggle("on", x.dataset.authtab === b.dataset.authtab)); }));
}
function renderAuthArea(mode) {
  const area = $("#auth-area");
  if (mode === "login") {
    area.innerHTML = `<form id="login-form">
        <label class="field"><span>Email</span><input class="plain" name="email" type="email" required autocomplete="username"></label>
        <label class="field" style="margin-top:12px"><span>Password</span><input class="plain" name="password" type="password" required autocomplete="current-password"></label>
        <p class="form-error" id="auth-error"></p>
        <button class="btn" type="submit" style="margin-top:14px;width:100%">Sign in</button></form>`;
    $("#login-form").addEventListener("submit", async ev => {
      ev.preventDefault(); const err = $("#auth-error"); err.textContent = "";
      const d = Object.fromEntries([...new FormData(ev.target)].map(([k, v]) => [k, String(v).trim()]));
      try {
        const r = await api("auth/login", { method: "POST", body: d, auth: false });
        state.token = r.token; state.user = r.user; localStorage.setItem("sv.token", r.token);
        await loadNotifications(); closeModal(); toast(`Welcome back, ${r.user.name}.`); await route(true);
      } catch (e) { err.textContent = e.message; }
    });
  } else {
    area.innerHTML = `<form id="register-form">
        <div class="grid-2"><label class="field"><span>Your name</span><input class="plain" name="name" required maxlength="120"></label>
        <label class="field"><span>I am a</span><select class="plain" name="role"><option value="student">Student</option><option value="teacher">Teacher</option></select></label></div>
        <label class="field" style="margin-top:12px"><span>Email</span><input class="plain" name="email" type="email" required autocomplete="username"></label>
        <label class="field" style="margin-top:12px"><span>Password (8+ characters)</span><input class="plain" name="password" type="password" required minlength="8" autocomplete="new-password"></label>
        <p class="form-error" id="auth-error"></p>
        <button class="btn" type="submit" style="margin-top:14px;width:100%">Create account</button></form>`;
    $("#register-form").addEventListener("submit", async ev => {
      ev.preventDefault(); const err = $("#auth-error"); err.textContent = "";
      const d = Object.fromEntries([...new FormData(ev.target)].map(([k, v]) => [k, String(v).trim()]));
      try {
        const r = await api("auth/register", { method: "POST", body: d, auth: false });
        state.token = r.token; state.user = r.user; localStorage.setItem("sv.token", r.token);
        await loadNotifications(); closeModal(); toast(`Welcome, ${r.user.name}.`); await route(true);
      } catch (e) { err.textContent = e.message; }
    });
  }
}

/* ----------------------------- tools: metronome & tuner ----------------------------- */
const metro = { ctx: null, timer: null, next: 0, beat: 0, bpm: 80, beats: 4, running: false };
const tuner = { ctx: null, stream: null, raf: 0, active: false };
function renderTools() {
  const box = $("#tools");
  if (!state.tool) { box.hidden = true; box.innerHTML = ""; return; }
  box.hidden = false;
  if (state.tool === "metronome") {
    box.innerHTML = `<div class="tt-head"><h3>Metronome</h3><button class="close-btn" data-action="close-tool" aria-label="Close metronome">×</button></div>
      <div class="big-number"><span id="bpm-number">${metro.bpm}</span> <small>BPM</small></div>
      <div class="beats" id="beats">${Array.from({ length: metro.beats }, (_, i) => `<span class="beat ${i === 0 ? "accent" : ""}"></span>`).join("")}</div>
      <input type="range" id="bpm-range" min="40" max="220" value="${metro.bpm}" aria-label="Tempo in beats per minute">
      <div class="tool-row"><button class="btn ghost small" data-action="bpm-step" data-step="-5">−5</button><button class="btn ghost small" data-action="bpm-step" data-step="5">+5</button>
        <select class="plain grow" id="beats-select" aria-label="Beats per bar">${[2, 3, 4, 6].map(n => `<option value="${n}" ${n === metro.beats ? "selected" : ""}>${n} beats per bar</option>`).join("")}</select></div>
      <div class="tool-row"><button class="btn ${metro.running ? "danger" : ""} grow" data-action="metro-toggle">${metro.running ? "Stop" : "Start"}</button><button class="btn ghost" data-action="metro-tap">Tap tempo</button></div>
      <p class="muted small" style="margin-top:10px">Set a tempo and press start to keep a steady beat.</p>`;
    $("#bpm-range").addEventListener("input", e => setBpm(Number(e.target.value)));
    $("#beats-select").addEventListener("change", e => { metro.beats = Number(e.target.value); if (metro.running) stopMetro(); renderTools(); });
  } else if (state.tool === "tuner") {
    box.innerHTML = `<div class="tt-head"><h3>Tuner</h3><button class="close-btn" data-action="close-tool" aria-label="Close tuner">×</button></div>
      <div class="tuner-note" id="tuner-note">—</div><div class="tuner-cents" id="tuner-cents">${tuner.active ? "Play a sustained note…" : "Microphone is off"}</div>
      <div class="tuner-meter"><span class="tick"></span><span class="needle" id="tuner-needle"></span></div>
      <div class="tool-row"><button class="btn ${tuner.active ? "danger" : ""} grow" data-action="tuner-toggle">${tuner.active ? "Stop listening" : "Start microphone"}</button></div>
      <p class="muted small" style="margin-top:10px">${tuner.active ? "Play one clear note." : "Allow microphone access when you are ready to tune."}</p>`;
  }
}
function setBpm(v) {
  metro.bpm = Math.max(40, Math.min(220, Math.round(v)));
  const n = $("#bpm-number"); if (n) n.textContent = metro.bpm;
  const r = $("#bpm-range"); if (r) r.value = metro.bpm;
}
function metroTick(time, accent) {
  const osc = metro.ctx.createOscillator(); const gain = metro.ctx.createGain();
  osc.type = accent ? "square" : "sine";
  osc.frequency.value = accent ? 1320 : 880;
  gain.gain.setValueAtTime(0.0001, time);
  gain.gain.exponentialRampToValueAtTime(accent ? 0.22 : 0.12, time + 0.006);
  gain.gain.exponentialRampToValueAtTime(0.0001, time + 0.07);
  osc.connect(gain); gain.connect(metro.ctx.destination);
  osc.start(time); osc.stop(time + 0.09);
  const beat = metro.beat % metro.beats;
  const ms = Math.max(0, (time - metro.ctx.currentTime) * 1000);
  setTimeout(() => {
    $$("#beats .beat").forEach((el, i) => el.classList.toggle("on", state.tool === "metronome" && i === beat));
  }, ms);
  metro.beat += 1;
}
function startMetro() {
  if (metro.running) return;
  metro.ctx = metro.ctx || new (window.AudioContext || window.webkitAudioContext)();
  if (metro.ctx.state === "suspended") metro.ctx.resume();
  metro.running = true; metro.next = metro.ctx.currentTime + 0.05; metro.beat = 0;
  metro.timer = setInterval(() => {
    while (metro.next < metro.ctx.currentTime + 0.12) { metroTick(metro.next, metro.beat % metro.beats === 0); metro.next += 60 / metro.bpm; }
  }, 25);
  renderTools();
}
function stopMetro() {
  metro.running = false; clearInterval(metro.timer); metro.timer = null;
  $$("#beats .beat").forEach(el => el.classList.remove("on"));
  renderTools();
}
let tapTimes = [];
function tapTempo() {
  const now = performance.now(); tapTimes.push(now); tapTimes = tapTimes.filter(t => now - t < 2500);
  if (tapTimes.length > 1) { const avg = (tapTimes[tapTimes.length - 1] - tapTimes[0]) / (tapTimes.length - 1); setBpm(60000 / avg); }
}
async function startTuner() {
  try {
    tuner.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    tuner.ctx = tuner.ctx || new (window.AudioContext || window.webkitAudioContext)();
    const src = tuner.ctx.createMediaStreamSource(tuner.stream);
    const analyser = tuner.ctx.createAnalyser(); analyser.fftSize = 4096; src.connect(analyser);
    tuner.analyser = analyser; tuner.active = true; renderTools();
    const buf = new Float32Array(analyser.fftSize);
    const loop = () => {
      if (!tuner.active) return;
      analyser.getFloatTimeDomainData(buf);
      const freq = autoCorrelate(buf, tuner.ctx.sampleRate);
      const noteEl = $("#tuner-note"), centsEl = $("#tuner-cents"), needle = $("#tuner-needle");
      if (freq && freq > 50 && freq < 2000) {
        const midi = Math.round(69 + 12 * Math.log2(freq / 440));
        const cents = Math.round(1200 * Math.log2(freq / (440 * Math.pow(2, (midi - 69) / 12))));
        const names = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"];
        noteEl.textContent = names[(midi % 12 + 12) % 12] + (Math.floor(midi / 12) - 1);
        centsEl.textContent = `${freq.toFixed(1)} Hz · ${cents > 0 ? "+" : ""}${cents} cents`;
        needle.style.left = Math.max(0, Math.min(100, 50 + cents / 2)) + "%";
        noteEl.style.color = Math.abs(cents) < 6 ? "var(--accent)" : "var(--ink)";
      } else if (noteEl) { noteEl.textContent = "—"; centsEl.textContent = "Play a sustained note…"; needle.style.left = "50%"; }
      tuner.raf = requestAnimationFrame(loop);
    };
    loop();
  } catch (e) { toast("Microphone access was not granted.", true); }
}
function stopTuner() {
  tuner.active = false; cancelAnimationFrame(tuner.raf);
  if (tuner.stream) tuner.stream.getTracks().forEach(t => t.stop());
  tuner.stream = null; renderTools();
}
function autoCorrelate(buf, sampleRate) {
  let size = buf.length, rms = 0;
  for (let i = 0; i < size; i++) rms += buf[i] * buf[i];
  rms = Math.sqrt(rms / size); if (rms < 0.008) return -1;
  let r1 = 0, r2 = size - 1, threshold = 0.2;
  for (let i = 0; i < size / 2; i++) if (Math.abs(buf[i]) < threshold) { r1 = i; break; }
  for (let i = 1; i < size / 2; i++) if (Math.abs(buf[size - i]) < threshold) { r2 = size - i; break; }
  const b = buf.slice(r1, r2); const n = b.length;
  if (n < 64) return -1;
  const c = new Array(n).fill(0);
  for (let i = 0; i < n; i++) for (let j = 0; j < n - i; j++) c[i] += b[j] * b[j + i];
  let d = 0; while (d < n - 1 && c[d] > c[d + 1]) d++;
  let maxval = -1, maxpos = -1;
  for (let i = d; i < n; i++) if (c[i] > maxval) { maxval = c[i]; maxpos = i; }
  let t = maxpos;
  if (t > 0 && t < n - 1) { const x1 = c[t - 1], x2 = c[t], x3 = c[t + 1]; const a = (x1 + x3 - 2 * x2) / 2, b2 = (x3 - x1) / 2; t = a ? t - b2 / (2 * a) : t; }
  return sampleRate / t;
}
function toggleTool(name) {
  if (state.tool === name) { state.tool = null; if (name === "metronome" && metro.running) stopMetro(); if (name === "tuner" && tuner.active) stopTuner(); }
  else { if (state.tool === "metronome" && metro.running) stopMetro(); if (state.tool === "tuner" && tuner.active) stopTuner(); state.tool = name; }
  renderTools();
  if (state.route.name) routeChromeRefresh();
}
function routeChromeRefresh() { $$(".tool-btn").forEach(b => b.classList.toggle("active", b.dataset.tool === state.tool)); }
window.addEventListener("beforeunload", () => { if (metro.running) stopMetro(); if (tuner.active) stopTuner(); });

/* ----------------------------- routing ----------------------------- */
async function route(force = false) {
  state.route = parseHash();
  const r = state.route;
  closeModal();
  try {
    if (r.name === "library") { state.scores = (await api("scores")).value || []; viewLibrary(); }
    else if (r.name === "score") await viewScore();
    else if (r.name === "studio") await viewStudio();
    else if (r.name === "assignment") await viewAssignment();
    else if (r.name === "notifications") await viewNotifications();
    else if (r.name === "admin") await viewAdmin();
    else go("library");
  } catch (e) {
    shell(`<div class="empty">${esc(e.message)}<br><br><a class="btn ghost" href="#/library">Back to the library</a></div>`, "Something went wrong");
  }
  window.scrollTo({ top: 0 });
  routeChromeRefresh();
}
window.addEventListener("hashchange", () => route());

/* ----------------------------- actions ----------------------------- */
document.addEventListener("click", async e => {
  const el = e.target.closest("[data-action]");
  if (!el) return;
  const act = el.dataset.action;
  if (act === "activity") showActivity();
  else if (act === "open-auth") openAuth();
  else if (act === "close-modal") closeModal();
  else if (act === "signout") { activity.length = 0; state.token = ""; state.user = null; state.notifications = []; state.assignments = []; state.submissions = []; state.score = null; state.scores = []; localStorage.removeItem("sv.token"); toast("Signed out."); go("library"); await route(); }
  else if (act === "new-score") scoreFormModal(null);
  else if (act === "open-score") go("score/" + el.dataset.id);
  else if (act === "edit-score") {
    try { const s = await api("scores/" + el.dataset.id); scoreFormModal(s); }
    catch (err) { toast(err.message, true); }
  }
  else if (act === "delete-score") {
    if (!confirm("Delete this score and its files? This cannot be undone.")) return;
    try { await api("scores/" + el.dataset.id, { method: "DELETE" }); toast("Score deleted."); go("library"); if (state.route.name === "library") await route(); else await route(); }
    catch (err) { toast(err.message, true); }
  }
  else if (act === "add-demo") addDemoModal(Number(el.dataset.id));
  else if (act === "assign") openAssignModal(Number(el.dataset.id));
  else if (act === "verify") {
    el.disabled = true;
    try {
      const d = await api(`scores/${Number(el.dataset.id)}/check`);
      openModal(`<div class="panel"><h2 id="modal-title">File integrity · ${d.id}</h2><p>Azure Functions compared the stored bytes against the SQL manifest.</p>
        ${d.files.map(f => `<div class="annotation"><strong>${esc(f.kind)} · ${esc(f.result)}</strong><br>${Number(f.expected_bytes).toLocaleString()} bytes · SHA-256 ${esc(f.expected_sha256.slice(0,16))}…</div>`).join("")}
        <button class="btn" data-action="close-modal">Done</button></div>`);
    } catch (e) { toast(e.message,true); }
    finally { el.disabled = false; }
  }
  else if (act === "translate-notes") {
    const box = $("#translation"); const lang = $("#translate-lang").value;
    el.disabled = true; box.hidden = false; box.textContent = "Translating the saved notes…";
    try { const d = await api("translate", { method: "POST", body: { id: Number(el.dataset.id), kind: el.dataset.kind || "score", to: lang } }); box.textContent = d.translated; }
    catch (err) { box.textContent = err.message; }
    el.disabled = false;
  }
  else if (act === "filter-instrument") { state.instrument = el.dataset.v; $$(".chip").forEach(c => c.classList.toggle("on", c.dataset.v === state.instrument)); libraryList(); }
  else if (act === "binding-answer") {
    try { await api(`teaching/bindings/${el.dataset.id}`, { method: "PUT", body: { status: el.dataset.status } }); toast(el.dataset.status === "active" ? "Student accepted into your studio." : "Request declined."); await loadNotifications(); await viewStudio(); }
    catch (err) { toast(err.message, true); }
  }
  else if (act === "remove-binding") {
    if (!confirm("Remove this student from your studio?")) return;
    try { await api(`teaching/bindings/${el.dataset.id}`, { method: "DELETE" }); toast("Student removed."); await viewStudio(); } catch (err) { toast(err.message, true); }
  }
  else if (act === "delete-assignment") {
    if (!confirm("Delete this assignment? Submissions will stay in the archive.")) return;
    try { await api(`teaching/assignments/${el.dataset.id}`, { method: "DELETE" }); toast("Assignment deleted."); await viewStudio(); } catch (err) { toast(err.message, true); }
  }
  else if (act === "watch-submission") {
    const slot = el.parentElement.querySelector(".video-slot");
    watchSubmission(el.dataset.id, slot, el.dataset.student === "1");
  }
  else if (act === "open-notification") await openNotification(Number(el.dataset.id));
  else if (act === "mark-all-read") {
    try { for (const n of state.notifications.filter(x => !x.read)) await api(`teaching/notifications/${n.id}`, { method: "PUT", body: {} }); await viewNotifications(); }
    catch (err) { toast(err.message, true); }
  }
  else if (act === "open-tool") toggleTool(el.dataset.tool);
  else if (act === "close-tool") { if (state.tool === "metronome" && metro.running) stopMetro(); if (state.tool === "tuner" && tuner.active) stopTuner(); state.tool = null; renderTools(); routeChromeRefresh(); }
  else if (act === "metro-toggle") { if (metro.running) stopMetro(); else startMetro(); }
  else if (act === "bpm-step") setBpm(metro.bpm + Number(el.dataset.step));
  else if (act === "metro-tap") tapTempo();
  else if (act === "tuner-toggle") { if (tuner.active) stopTuner(); else await startTuner(); }
});

document.addEventListener("input", e => {
  if (e.target.id === "search") { state.query = e.target.value; libraryList(); }
  if (e.target.id === "level-filter") { state.level = e.target.value; libraryList(); }
});

document.addEventListener("submit", e => {
  if (e.target.id === "score-form") { e.preventDefault(); submitScoreForm(e.target); }
});

/* ----------------------------- boot ----------------------------- */
async function boot() {
  if (state.token) {
    try { const d = await api("auth/me"); state.user = d.user; }
    catch { state.token = ""; localStorage.removeItem("sv.token"); }
  }
  if (state.user) await loadNotifications();
  await route();
}
boot();
