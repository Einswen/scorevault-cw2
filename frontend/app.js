/* ScoreVault front end — talks to the deployed Logic Apps endpoints.
 * Endpoint URLs are generated into config.js after deployment.
 */
const API = window.SCOREVAULT_API || {};

const $ = (s) => document.querySelector(s);
let editingId = null;

function setStatus(msg, ok = true) {
  const el = $("#status");
  el.textContent = msg;
  el.style.color = ok ? "#0a7d33" : "#b00020";
}

async function request(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    let msg = res.status + " " + res.statusText;
    try { msg += " — " + (await res.text()).slice(0, 200); } catch (e) {}
    throw new Error(msg);
  }
  if (res.status === 204) return null;
  const text = await res.text();
  return text ? JSON.parse(text) : null;
}

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function rowTemplate(s) {
  return `<tr data-id="${s.id}">
    <td>${escapeHtml(s.title)}</td>
    <td>${escapeHtml(s.composer)}</td>
    <td>${escapeHtml(s.instrument || "")}</td>
    <td>${s.difficulty ?? ""}</td>
    <td><span class="tag ${s.license_type}">${s.license_type}</span></td>
    <td>${escapeHtml(s.score_file_name || "—")}</td>
    <td class="row-actions">
      <button data-act="view" title="View">👁</button>
      <button data-act="edit" title="Edit">✎</button>
      <button data-act="del" title="Delete">🗑</button>
    </td>
  </tr>`;
}

async function load() {
  try {
    const data = await request(API.raa);
    let rows = (data && (data.value || data.items || data)) || [];
    const q = $("#search").value.trim().toLowerCase();
    const inst = $("#filter-instrument").value;
    if (q) rows = rows.filter((s) => ((s.title || "") + " " + (s.composer || "")).toLowerCase().includes(q));
    if (inst) rows = rows.filter((s) => s.instrument === inst);
    $("#rows").innerHTML = rows.map(rowTemplate).join("");
    $("#empty").classList.toggle("hidden", rows.length > 0);
    setStatus(rows.length + " score(s) loaded");
  } catch (e) {
    setStatus("Load failed: " + e.message, false);
  }
}

function openForm(score) {
  editingId = score ? score.id : null;
  $("#form-title").textContent = score ? "Edit score #" + score.id : "New score";
  $("#f-id").value = score ? score.id : "";
  $("#f-title").value = score ? score.title : "";
  $("#f-composer").value = score ? score.composer : "";
  $("#f-instrument").value = score ? score.instrument || "Piano" : "Piano";
  $("#f-genre").value = score ? score.genre || "" : "";
  $("#f-difficulty").value = score && score.difficulty ? score.difficulty : "";
  $("#f-key").value = score ? score.key_signature || "" : "";
  $("#f-license").value = score ? score.license_type : "LICENSED";
  $("#f-description").value = score ? score.description || "" : "";
  $("#form-card").classList.remove("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).slice(String(r.result).indexOf(",") + 1));
    r.onerror = reject;
    r.readAsDataURL(file);
  });
}

async function save(e) {
  e.preventDefault();
  const payload = {
    title: $("#f-title").value.trim(),
    composer: $("#f-composer").value.trim(),
    instrument: $("#f-instrument").value,
    genre: $("#f-genre").value.trim() || null,
    difficulty: $("#f-difficulty").value ? Number($("#f-difficulty").value) : null,
    key_signature: $("#f-key").value.trim() || null,
    license_type: $("#f-license").value,
    description: $("#f-description").value.trim() || null,
  };
  const file = $("#f-file").files[0];
  if (file) {
    payload.file_name = file.name;
    payload.file_content = await readFileAsBase64(file);
  }
  try {
    if (editingId) {
      await request(API.uia + "&id=" + editingId, { method: "PUT", body: JSON.stringify(payload) });
      setStatus("Updated score #" + editingId);
    } else {
      const created = await request(API.cia, { method: "POST", body: JSON.stringify(payload) });
      const id = created && created.id;
      setStatus("Created score #" + id);
      const vid = $("#f-video").files[0];
      if (id && vid) {
        const content = await readFileAsBase64(vid);
        await request(API.vup + "&id=" + id, { method: "POST", body: JSON.stringify({ file_name: vid.name, file_content: content }) });
        setStatus("Created score #" + id + " with demo video");
      }
    }
    $("#form-card").classList.add("hidden");
    await load();
  } catch (err) {
    setStatus("Save failed: " + err.message, false);
  }
}

async function onAction(e) {
  const btn = e.target.closest("button[data-act]");
  if (!btn) return;
  const id = btn.closest("tr").dataset.id;
  const act = btn.dataset.act;
  try {
    if (act === "del") {
      if (!confirm("Delete score #" + id + "?")) return;
      await request(API.dia + "&id=" + id, { method: "DELETE" });
      setStatus("Deleted #" + id);
      await load();
    } else {
      const s = await request(API.ria + "&id=" + id);
      openForm(act === "edit" ? s : { ...s, id: s.id });
      if (act === "view") $("#form-title").textContent = "View score #" + id;
    }
  } catch (err) {
    setStatus("Action failed: " + err.message, false);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  $("#btn-new").addEventListener("click", () => openForm(null));
  $("#btn-cancel").addEventListener("click", () => $("#form-card").classList.add("hidden"));
  $("#btn-stats").addEventListener("click", showStats);
  $("#btn-translate").addEventListener("click", translateDescription);
  $("#score-form").addEventListener("submit", save);
  $("#rows").addEventListener("click", onAction);
  $("#search").addEventListener("input", () => load());
  $("#filter-instrument").addEventListener("change", () => load());
  load();
});

async function showStats() {
  const base = (API.functions || "").replace(/\/$/, "");
  try {
    const data = await request(base + "/api/stats");
    $("#stats-out").textContent = JSON.stringify(data, null, 2);
    $("#stats-card").classList.remove("hidden");
    setStatus("Statistics loaded from Azure Function");
  } catch (err) {
    setStatus("Stats failed: " + err.message, false);
  }
}

async function translateDescription() {
  const base = (API.functions || "").replace(/\/$/, "");
  const text = ($("#f-description").value || $("#f-title").value || "").trim();
  if (!text) {
    setStatus("Enter a description or title first", false);
    return;
  }
  try {
    const data = await request(base + "/api/translate", {
      method: "POST",
      body: JSON.stringify({ text, to: "zh-Hans" }),
    });
    const out = $("#translate-out");
    out.textContent = "Translation: " + data.translated;
    out.classList.remove("hidden");
    setStatus("Translated with Azure AI Translator");
  } catch (err) {
    setStatus("Translate failed: " + err.message, false);
  }
}
