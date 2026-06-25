/** Tool registration panel: interactive param builder + function CRUD. */

import { api, escapeHtml, $ } from "./api.js";

// ── Parameter builder ─────────────────────────────────────────────────────────

const PARAM_TYPES = ["string", "integer", "number", "boolean", "array"];

let paramRows = [];

function buildParamRow(data = {}) {
  const id = Date.now() + Math.random();
  const row = {
    id,
    name:        data.name        || "",
    type:        data.type        || "string",
    description: data.description || "",
    required:    data.required    ?? false,
  };
  paramRows.push(row);
  return row;
}

function renderParams() {
  const container = $("paramList");
  container.innerHTML = "";

  if (!paramRows.length) {
    container.innerHTML = `<p class="hint" style="margin:0 0 6px">No parameters — tool receives no arguments.</p>`;
    return;
  }

  paramRows.forEach((row) => {
    const el = document.createElement("div");
    el.className = "param-row";
    el.dataset.id = row.id;
    el.innerHTML = `
      <input class="p-name" placeholder="param_name" value="${escapeHtml(row.name)}" />
      <select class="p-type">
        ${PARAM_TYPES.map(t => `<option value="${t}"${t === row.type ? " selected" : ""}>${t}</option>`).join("")}
      </select>
      <input class="p-desc" placeholder="Description" value="${escapeHtml(row.description)}" />
      <label class="param-req"><input class="p-req" type="checkbox" ${row.required ? "checked" : ""} /> req</label>
      <button class="icon p-del" title="Remove">✕</button>`;

    el.querySelector(".p-name").addEventListener("input",  e => { row.name = e.target.value; });
    el.querySelector(".p-type").addEventListener("change", e => { row.type = e.target.value; });
    el.querySelector(".p-desc").addEventListener("input",  e => { row.description = e.target.value; });
    el.querySelector(".p-req").addEventListener("change",  e => { row.required = e.target.checked; });
    el.querySelector(".p-del").addEventListener("click",   () => {
      paramRows = paramRows.filter(r => r.id !== row.id);
      renderParams();
    });

    container.appendChild(el);
  });
}

function buildSchema() {
  const properties = {};
  const required = [];
  for (const row of paramRows) {
    const name = row.name.trim();
    if (!name) continue;
    properties[name] = { type: row.type };
    if (row.description.trim()) properties[name].description = row.description.trim();
    if (row.required) required.push(name);
  }
  const schema = { type: "object", properties };
  if (required.length) schema.required = required;
  return schema;
}

export function addParam() {
  buildParamRow();
  renderParams();
}

// ── chart_type visibility ─────────────────────────────────────────────────────

export function onResponseTypeChange() {
  const rt  = $("fResponseType").value;
  const row = $("chartTypeRow");
  row.style.display = rt === "chart" ? "" : "none";
}

// ── Status ────────────────────────────────────────────────────────────────────

function setStatus(msg, ok) {
  const el = $("formStatus");
  el.textContent = msg;
  el.className = `status ${ok ? "ok" : "err"}`;
}

// ── Validate ──────────────────────────────────────────────────────────────────

export async function validate() {
  const code = $("fCode").value;
  try {
    const res = await api("/api/functions/validate", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
    setStatus(res.valid ? "✓ Code is valid" : "✗ " + res.error, res.valid);
  } catch (e) {
    setStatus(e.message, false);
  }
}

// ── Register ──────────────────────────────────────────────────────────────────

export async function register() {
  const name = $("fName").value.trim();
  const desc = $("fDesc").value.trim();
  const code = $("fCode").value.trim();
  const rt   = $("fResponseType").value;
  const ct   = rt === "chart" ? ($("fChartType").value || null) : null;

  if (!name)  return setStatus("Name is required.", false);
  if (!code)  return setStatus("Code is required.", false);

  // Validate name format
  if (!/^[a-zA-Z_][a-zA-Z0-9_]{0,63}$/.test(name))
    return setStatus("Name must start with a letter/underscore and use only alphanumeric/underscore characters.", false);

  const parameters = buildSchema();

  try {
    await api("/api/functions", {
      method: "POST",
      body: JSON.stringify({ name, description: desc, parameters, code, response_type: rt, chart_type: ct }),
    });
    setStatus("✓ Registered and live for the chat model.", true);
    // reset form
    $("fName").value = "";
    $("fDesc").value = "";
    $("fCode").value = "";
    $("fResponseType").value = "text";
    onResponseTypeChange();
    paramRows = [];
    renderParams();
    loadFunctions();
  } catch (e) {
    setStatus(e.message, false);
  }
}

// ── Function list ─────────────────────────────────────────────────────────────

export async function loadFunctions() {
  const container = $("fnList");
  try {
    const { functions } = await api("/api/functions");
    if (!functions.length) {
      container.innerHTML = `<p class="hint">No tools registered yet.</p>`;
      return;
    }

    container.innerHTML = functions.map(f => {
      const rt = f.response_type || "text";
      const ct = f.chart_type;
      const rtLabel = ct ? `${rt} · ${ct}` : rt;
      return `<div class="fn-card" id="fn-${f.id}">
        <div class="fn-top">
          <span class="fn-name">${escapeHtml(f.name)}</span>
          <div class="fn-meta">
            <span class="badge ${rt}">${escapeHtml(rtLabel)}</span>
            <span class="badge ${f.enabled ? "on" : ""}">${f.enabled ? "enabled" : "disabled"}</span>
          </div>
        </div>
        ${f.description ? `<div class="fn-desc">${escapeHtml(f.description)}</div>` : ""}
        <div class="fn-actions">
          <button class="ghost" onclick="window.__toggleFn(${f.id})">${f.enabled ? "Disable" : "Enable"}</button>
          <button class="danger" onclick="window.__deleteFn(${f.id})">Delete</button>
        </div>
      </div>`;
    }).join("");
  } catch (e) {
    container.innerHTML = `<p class="hint" style="color:var(--red)">${escapeHtml(e.message)}</p>`;
  }
}

export async function toggleFn(id) {
  await api(`/api/functions/${id}/toggle`, { method: "POST" });
  loadFunctions();
}

export async function deleteFn(id) {
  if (!confirm("Delete this tool?")) return;
  await api(`/api/functions/${id}`, { method: "DELETE" });
  loadFunctions();
}

// Expose for inline onclick (no global module scope leakage otherwise).
window.__toggleFn = toggleFn;
window.__deleteFn = deleteFn;

// Init
renderParams();
