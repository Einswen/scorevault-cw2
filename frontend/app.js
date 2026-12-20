"use strict";
const API = window.SCOREVAULT_API.origin;
const $ = s => document.querySelector(s);
const form = $("#score-form");
const fields = form.elements;
const esc = value => String(value ?? "").replace(/[&<>"']/g,
  c => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[c]);
const labels = {ORIGINAL:"Original", PUBLIC_DOMAIN:"Public domain", LICENSED:"Licensed",
  CLASSROOM_ONLY:"Classroom copy", PRIVATE:"Teacher only", PUBLIC:"Everyone"};
const log = [];
let translation = null;
let rows = [], current = null, editing = null, key = "", detailVersion = 0, listVersion = 0, saving = false;
function status(text = "", error = false) {
  $("#status").textContent = text;
  $("#status").classList.toggle("error", error);
}

async function request(path, method = "GET", data, token = key) {
  const headers = {};
  if (data) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = "Bearer " + token;
  const start = performance.now();
  const event = {url: API + "/api/" + path, method, path, role: token ? "Teacher" : "Reader"};
  try {
    const res = await fetch(event.url, {method, headers, cache:"no-store",
      body: data && JSON.stringify(data), signal: AbortSignal.timeout(95000)});
    event.code = res.status;
    const out = res.status === 204 ? {} : await res.json().catch(() => null);
    if (out?.trace) event.trace = out.trace;
    if (res.status === 204 && method === "DELETE" && res.headers.get("X-Workflow-Uri")) {
      event.trace = {operation:"DIA", uri:res.headers.get("X-Workflow-Uri"), run:res.headers.get("X-Workflow-Run")};
    }
    if (event.trace?.uri) event.trace.uri = event.trace.uri.split(/[?#]/)[0];
    if (path === "scores" && method === "POST" && out?.id) event.created = Number(out.id);
    if (path === "translate") event.record = Number(data.id);
    if (!res.ok || !out) {
      const failure = new Error(`${res.status} · ${out?.error || "Service unavailable. Try refreshing."}`);
      failure.code = res.status;
      throw failure;
    }
    return out;
  } catch (err) {
    if (err.code && err instanceof Error && !(err instanceof DOMException)) throw err;
    throw new Error("Cannot reach the service. Refresh before retrying.");
  } finally {
    event.ms = Math.round(performance.now() - start);
    log.unshift(event);
    log.length = Math.min(log.length, 30);
  }
}

function rowTemplate(s) {
  const files = [s.score_verified && "Score", s.video_verified && "Video"].filter(Boolean);
  return `<tr data-id="${Number(s.id)}" class="${current?.id === s.id ? "selected" : ""}">
    <td><button data-act="view" aria-pressed="${current?.id === s.id}">${esc(s.title)}</button><small>${esc(s.composer)}</small></td>
    <td>${esc(s.instrument)}</td><td>${Number(s.difficulty) || "–"}</td>
    <td>${s.status !== "READY" ? esc(s.status) : files.join(" + ") || "–"}</td>
  </tr>`;
}
function renderList() {
  const q = $("#search").value.trim().toLowerCase();
  const instrument = $("#filter-instrument").value;
  const visible = rows.filter(s => (!instrument || s.instrument === instrument) &&
    [s.title, s.composer, s.description].join(" ").toLowerCase().includes(q));
  $("#rows").innerHTML = visible.map(rowTemplate).join("");
  $("#count").textContent = visible.length + (visible.length === 1 ? " score" : " scores");
  $("#empty").hidden = !!visible.length;
  $("#empty").textContent = rows.length ? "No matching scores. Try another title or instrument." : "No scores yet.";
}
function setMode() {
  $("#mode").textContent = key ? "Teacher view" : "Reader view";
  $("#btn-new").hidden = !key;
  $("#btn-role").textContent = key ? "Switch to reader" : "Teacher sign in";
}
function resetDetail() {
  detailVersion++;
  current = translation = null;
  $("#detail").innerHTML = '<p class="quiet">Select a title to see its practice notes and files.</p>';
}

async function load(selected, notice = "") {
  const version = ++listVersion;
  const token = key;
  status("Loading library…");
  try {
    const data = await request("scores");
    if (version !== listVersion || key !== token) return;
    if (!Array.isArray(data.value) || data.teacher !== !!token) throw new Error("Cannot verify access. Sign in again.");
    rows = data.value;
    const inst = $("#filter-instrument");
    const previous = inst.value;
    const values = [...new Set(rows.map(s => s.instrument).filter(Boolean))].sort();
    inst.replaceChildren(new Option("All instruments", ""), ...values.map(v => new Option(v, v)));
    if (values.includes(previous)) inst.value = previous;
    resetDetail();
    renderList();
    const id = selected || rows.find(s => s.score_verified)?.id || rows.find(s => s.description)?.id || rows[0]?.id;
    if (id) await view(id, false);
    if (version === listVersion && !$("#status").classList.contains("error")) status(notice);
  } catch (err) {
    if (version === listVersion) status([notice, err.message].filter(Boolean).join(" "), true);
  }
}

function media(s, kind) {
  const name = s[kind + "_file_name"];
  if (!name) return "";
  const verified = s[kind + "_verified"];
  const access = s[kind + "_access"];
  const title = kind === "score" ? "Open score" : "Play demo";
  const rights = kind === "score" ? s.license_type : s.video_license;
  const evidence = s[kind + "_evidence"];
  return `<section class="file">
    <strong>${esc(name)}</strong>
    <small>${esc(labels[rights] || "Unverified")} · ${esc(labels[access] || "Teacher only")}</small>
    ${evidence ? `<small>${esc(evidence)}</small>` : ""}
    ${verified ? `<button class="outline" data-file="${kind}">${title}</button>` : '<small>Legacy sample · file unavailable</small>'}
  </section>`;
}

async function view(id, moveFocus = true) {
  const version = ++detailVersion;
  const detail = $("#detail");
  current = translation = null;
  detail.innerHTML = "<p>Opening score…</p>";
  status();
  try {
    const s = await request("scores/" + id);
    if (version !== detailVersion) return;
    current = s;
    renderList();
    const ready = s.status === "READY";
    const check = ready && s.score_verified ? '<button data-act="check">Check files</button>' : "";
    detail.innerHTML = `<div class="head"><span class="eyebrow">Score ${Number(s.id)}</span>
      ${key ? `<div class="controls">${check}${ready ? '<button data-act="edit">Edit</button>' : ""}<button data-act="del">Delete</button></div>` : ""}</div>
      <h2>${esc(s.title)}</h2><p class="composer">${esc(s.composer)}</p>
      <p class="meta">${[s.instrument,s.genre,s.key_signature,s.difficulty && "Level "+s.difficulty].filter(Boolean).map(esc).join(" · ")}</p>
      ${ready ? `<p class="notes">${esc(s.description || "No practice notes yet.")}</p>
        <div class="controls translate">
          <select id="language" aria-label="Translation language"><option value="zh-Hans">简体中文</option><option value="fr">Français</option><option value="es">Español</option><option value="en">English</option></select>
          <button data-act="translate">Translate ${s.description ? "notes" : "title"}</button>
        </div><div role="status" id="translation"></div>
        ${media(s,"score") || "<p class='quiet'>Catalogue entry only</p>"}${media(s,"video")}`
        : "<p>Unfinished operation. Review the activity before cleanup.</p>"}
      <div role="status" class="error" id="file-error"></div>`;
    if (moveFocus && matchMedia("(max-width: 850px)").matches) {
      detail.focus({preventScroll:true});
      detail.scrollIntoView({block:"start"});
    }
  } catch (err) {
    if (version !== detailVersion) return;
    resetDetail();
    renderList();
    status(err.message, true);
  }
}

function openForm(s) {
  editing = s;
  form.reset();
  $("#form-title").textContent = s ? "Edit score " + s.id : "New score";
  $("#file-label").hidden = !!s;
  $("#f-file").required = !s;
  $("#video-label").hidden = !!s?.video_file_name;
  $("#form-card .error").textContent = "";
  $("#save-info").textContent = s ? "Existing files stay attached." : "Choose an audience for each file.";
  if (s) {
    for (const field of form.elements) {
      if (field.name && s[field.name] != null) field.value = s[field.name];
    }
    if (s.license_type === "CLASSROOM_ONLY") fields.license_type.value = "LICENSED";
  }
  fields.score_evidence.required = !s || !!s.score_file_name;
  videoOptions();
  $("#form-card").showModal();
}

function videoOptions() {
  const required = !!(editing?.video_file_name || $("#f-video").files.length);
  $("#video-rights").hidden = !required;
  fields.video_evidence.required = required;
}

async function fileData(file, max) {
  if (!file || !file.size || file.size > max * 1024 ** 2) throw new Error(`Choose a non-empty file up to ${max} MiB.`);
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({file_name:file.name, file_content:reader.result.split(",")[1]});
    reader.onerror = () => reject(new Error("Cannot read that file."));
    reader.readAsDataURL(file);
  });
}

async function save(event) {
  event.preventDefault();
  if (saving) return;
  const error = $("#form-card .error");
  const data = Object.fromEntries([...new FormData(form)].map(([name, value]) => [name, value.trim()]));
  data.difficulty = data.difficulty ? Number(data.difficulty) : null;
  const video = $("#f-video").files[0];
  const score = $("#f-file").files[0];
  error.textContent = "";
  saving = true;
  $("#submit").disabled = true;
  $("#form-card [data-close]").disabled = true;
  let id;
  try {
    const attachment = video && await fileData(video, 12);
    if (!editing) Object.assign(data, await fileData(score, 6));
    $("#save-info").textContent = "Saving score…";
    const result = editing ? await request("scores/" + editing.id, "PUT", data) : await request("scores","POST",data);
    id = result.id;
    if (attachment) {
      $("#save-info").textContent = "Attaching video…";
      await request(`scores/${id}/video`,"POST",{...attachment,video_access:data.video_access,
        video_license:data.video_license,video_evidence:data.video_evidence});
    }
    $("#form-card").close();
    $("#search").value = $("#filter-instrument").value = "";
    await load(id, `${editing ? "Updated" : "Created"} score ${id}.`);
  } catch (err) {
    if (id) {
      $("#form-card").close();
      await load(id);
      status(`Score ${id} saved. Video was not confirmed. Refresh and use Edit to retry. ${err.message}`, true);
    } else error.textContent = err.message;
  } finally {
    saving = false;
    $("#submit").disabled = $("#form-card [data-close]").disabled = false;
    $("#save-info").textContent = "";
  }
}

function panel(title, html) {
  $("#panel-title").textContent = title;
  $("#panel-body").innerHTML = html;
  $("#panel").showModal();
  $("#panel").scrollTop = 0;
}
function activity() {
  panel("API activity", `<div class="controls" id="filters">
    <button aria-pressed="true">All</button><button aria-pressed="false">Changes</button>
    <button aria-pressed="false">File access</button></div><ol class="events"></ol>`);
  const buttons = [...document.querySelectorAll("#filters button")];
  function show(index) {
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === index)));
    const entries = log.filter(e => index === 0 || (index === 1
      ? e.method !== "GET" && e.path !== "translate"
      : e.method === "GET" && /\/(score|video)$/.test(e.path)));
    $(".events").innerHTML = entries.map((e,i) => `<li><details ${i === 0 ? "open" : ""}>
      <summary><b>${esc(e.method)} /${esc(e.path)}</b> ${e.created ? "→ #"+e.created : e.record ? " · #"+e.record : ""}
        <strong class="${e.code >= 400 || !e.code ? "error" : ""}">${e.code || "Offline"}</strong>
        ${esc(e.trace?.operation)} <span>${e.role} · ${e.ms} ms</span></summary>
      <code>${esc(e.url)}</code>${e.trace?.uri ? `<code>${esc(e.trace.uri)}</code>` : ""}
      ${e.trace?.run ? `<small>Run ${esc(e.trace.run)}</small>` : ""}
      </details></li>`).join("") || "<li>No matching requests in this tab.</li>";
  }
  buttons.forEach((b,i) => b.onclick = () => show(i));
  show(0);
}
async function insights() {
  panel("Library insights", "<p>Counting published scores…</p>");
  const body = $("#panel-body");
  const loading = body.firstChild;
  try {
    const stats = await request("stats");
    if (body.firstChild !== loading) return;
    const bars = Object.entries(stats.by_instrument).map(([name, count]) =>
      `<div class="bar"><span>${esc(name)}</span><progress value="${Number(count)}" max="${Number(stats.total)}"></progress><b>${Number(count)}</b></div>`).join("");
    body.innerHTML = `<p>${Number(stats.total)} published · ${Number(stats.public_scores)} open scores · ${Number(stats.with_demo)} with demos</p>
      <h3>By instrument</h3>${bars}<h3>By rights basis</h3>
      ${Object.entries(stats.by_license).map(([k,v])=>`<p>${esc(labels[k] || k)} · ${Number(v)}</p>`).join("")}
      <small>Azure Functions · live catalogue</small>`;
  } catch (err) { if (body.firstChild === loading) body.textContent = err.message; }
}

async function checkFiles(s) {
  panel("Check files", "<p>Comparing the stored files with the upload records…</p>");
  const body = $("#panel-body");
  const loading = body.firstChild;
  try {
    const report = await request("scores/" + s.id + "/check");
    if (body.firstChild !== loading || current !== s) return;
    if (report.id !== s.id || !report.files?.length) throw new Error("Refresh the score and try again.");
    const files = report.files.map(f => {
      const matched = f.result === "match";
      const result = matched ? "SHA-256 match" : f.result === "missing" ? "File missing" : "Content mismatch";
      return `<section class="audit">
        <div class="head"><b>${f.kind === "score" ? "Sheet music" : "Video"} · ${esc(labels[f.audience])}</b>
          <strong class="${matched ? "verified" : "error"}">${result}</strong></div>
        <code>${esc(f.path)}</code>
        <small>SQL · ${Number(f.expected_bytes).toLocaleString()} bytes · ${esc(f.expected_sha256.slice(0,16))}…</small>
        ${f.actual_sha256 ? `<small>Blob · ${Number(f.bytes_read).toLocaleString()} bytes read · ${esc(f.actual_sha256.slice(0,16))}…</small>` : ""}
        </section>`;
    }).join("");
    body.innerHTML = `<p>Score ${Number(s.id)} · ${esc(s.title)}</p>${files}
      <small>Azure Functions compared the full file hashes at ${esc(new Date(report.checked_at).toLocaleTimeString())}. Only the first 16 characters are shown.</small>`;
  } catch (err) {
    if (body.firstChild === loading) body.textContent = err.message;
  }
}

function practiceNote(s) {
  if (!s.description && !translation) return "";
  return `<div class="cue"><div><small>${s.description ? "Practice note" : "Title"}</small>
    ${esc(s.description || s.title)}</div>${translation ? `<div lang="${esc(translation.to)}"><small>Azure AI Translator</small>
    ${esc(translation.translated)}</div>` : ""}</div>`;
}

async function detailAction(event) {
  const btn = event.target.closest("button");
  const s = current;
  if (!s || !btn) return;
  const kind = btn.dataset.file;
  const action = btn.dataset.act;
  if (action === "check") return checkFiles(s);
  if (action === "edit") return openForm(s);
  if (action === "del") {
    $("#remove-copy").textContent = `Remove “${s.title}” and its attached files from the library? This cannot be undone here.`;
    $("#remove .error").textContent = "";
    $("#remove").showModal();
    return;
  }
  const out = action === "translate" ? $("#translation") : $("#file-error");
  out.textContent = "Working…";
  btn.disabled = true;
  try {
    if (action === "translate") {
      const to = $("#language").value;
      const data = await request("translate","POST",{id:s.id,to});
      if (current !== s || $("#language")?.value !== to) return;
      if (data.id !== s.id || data.to !== to || data.source !== (s.description?.trim() || s.title)) {
        throw new Error("The saved note changed. Refresh this score before translating.");
      }
      translation = data;
      out.textContent = data.translated + " · Azure AI Translator";
    } else if (kind) {
      const file = await request(`scores/${s.id}/${kind}`);
      if (s !== current) return;
      const url = new URL(file.url);
      if (url.origin !== "https://stscorevaultb01089110.blob.core.windows.net" || !url.pathname.startsWith("/library/")) throw new Error("Unexpected storage location.");
      out.textContent = "";
      const name = s[kind + "_file_name"];
      const media = kind === "video" ? '<video controls playsinline autoplay></video>' :
        /\.pdf$/i.test(name) ? '<iframe title="Sheet music"></iframe>' :
        /\.(png|jpe?g)$/i.test(name) ? '<img alt="Sheet music">' : "";
      panel(name, `${practiceNote(s)}${media}<p><a target="_blank" rel="noopener noreferrer">Open file</a> · ${Number(file.bytes).toLocaleString()} bytes</p>
        <small>Read-only link · expires ${esc(new Date(file.expires).toLocaleTimeString())}</small>`);
      $("#panel-body a").href = url.href;
      if (media) $("#panel-body :is(iframe,video,img)").src = url.href;
    }
  } catch (err) {
    out.textContent = err.message;
    if (out.isConnected) out.scrollIntoView({block:"nearest"});
  }
  finally { btn.disabled = false; }
}

async function removeCurrent() {
  const id = current.id;
  const btn = $("#confirm-delete");
  btn.disabled = true;
  $("#remove [data-close]").disabled = true;
  try {
    await request("scores/" + id, "DELETE");
    $("#remove").close();
    resetDetail();
    rows = rows.filter(s => s.id !== id);
    renderList();
    let notice = `Deleted score ${id}.`;
    try {
      await request("scores/" + id);
      notice = "Deletion returned success but the record is still visible. Refresh the catalogue.";
    } catch (err) { notice += err.code === 404 ? " Read-back returned 404." : " Read-back could not be verified."; }
    await load(null, notice);
  } catch (err) { $("#remove .error").textContent = err.message; }
  finally { btn.disabled = $("#remove [data-close]").disabled = false; }
}

$("#login-form").onsubmit = async e => {
  e.preventDefault();
  const candidate = $("#key").value.trim();
  const button = $("#login .primary");
  button.disabled = true;
  try {
    const data = await request("scores","GET",null,candidate);
    if (!data.teacher || !candidate) throw new Error("Teacher access was not granted.");
    key = candidate;
    $("#login").close();
    setMode();
    await load(current?.id);
  } catch (err) { $("#login .error").textContent = err.message; }
  finally { button.disabled = false; }
};
$("#btn-role").onclick = () => {
  if (!key) {
    $("#login .error").textContent = "";
    $("#login").showModal();
    return;
  }
  const id = current?.id;
  key = "";
  form.reset();
  editing = null;
  resetDetail();
  rows = [];
  renderList();
  setMode();
  load(id);
};
$("#login").onclose = () => { $("#key").value = ""; };
$("#panel").onclose = () => $("#panel-body").replaceChildren();
document.querySelectorAll("[data-close]").forEach(btn => btn.onclick = () => btn.closest("dialog").close());
$("#form-card").oncancel = e => { if (saving) e.preventDefault(); };
$("#remove").oncancel = e => { if ($("#confirm-delete").disabled) e.preventDefault(); };
$("#btn-new").onclick = () => openForm(null);
$("#btn-refresh").onclick = () => load(current?.id);
$("#btn-log").onclick = activity;
$("#btn-stats").onclick = insights;
$("#confirm-delete").onclick = removeCurrent;
$("#f-video").onchange = videoOptions;
$("#f-file").onchange = () => {
  if (!fields.title.value && $("#f-file").files[0]) fields.title.value = $("#f-file").files[0].name.replace(/\.[^.]+$/, "").replace(/[-_]/g, " ");
};
$("#search").oninput = $("#filter-instrument").onchange = renderList;
$("#rows").onclick = e => {
  const row = e.target.closest("tr[data-id]");
  if (row) view(row.dataset.id);
};
$("#detail").onclick = detailAction;
$("#detail").onchange = e => {
  if (e.target.id === "language") {
    translation = null;
    $("#translation").textContent = "";
  }
};
form.onsubmit = save;
setMode();
load();
