/** Chat panel: message rendering + send logic. */

import { api, escapeHtml, $ } from "./api.js";

// ── Result renderers ──────────────────────────────────────────────────────────

const PIE_COLORS = [
  "#6ea8fe","#7ee2a8","#c084fc","#f59e0b","#34d399",
  "#f472b6","#60a5fa","#a78bfa","#fb923c","#4ade80",
];

function renderTable(data) {
  const rows = Array.isArray(data) ? data
    : data && typeof data === "object" && "products" in data ? data.products
    : null;
  if (!rows || !rows.length) return `<span style="color:var(--muted)">No data</span>`;

  const cols = Object.keys(rows[0]);
  const th = cols.map(c => `<th>${escapeHtml(c)}</th>`).join("");
  const trs = rows.map(r =>
    `<tr>${cols.map(c => `<td>${escapeHtml(String(r[c] ?? ""))}</td>`).join("")}</tr>`
  ).join("");
  return `<table class="result-table"><thead><tr>${th}</tr></thead><tbody>${trs}</tbody></table>`;
}

function renderBarChart(data) {
  const rows = Array.isArray(data) ? data : Object.entries(data).map(([k,v]) => ({key:k,val:v}));
  if (!rows.length) return `<span style="color:var(--muted)">No data</span>`;

  const keys = Object.keys(rows[0]);
  const labelKey = keys.find(k => typeof rows[0][k] === "string") || keys[0];
  const valKey   = keys.find(k => typeof rows[0][k] === "number" && k !== labelKey) || keys[1];
  const max = Math.max(...rows.map(r => Number(r[valKey]) || 0)) || 1;

  const bars = rows.map(r => {
    const pct = ((Number(r[valKey]) || 0) / max * 100).toFixed(1);
    const label = escapeHtml(String(r[labelKey] ?? ""));
    const val   = escapeHtml(String(r[valKey] ?? ""));
    return `<div class="chart-row">
      <div class="chart-label" title="${label}">${label}</div>
      <div class="chart-bar-track"><div class="chart-bar-fill" style="width:${pct}%"></div></div>
      <div class="chart-value">${val}</div>
    </div>`;
  }).join("");
  return `<div class="chart-wrap">${bars}</div>`;
}

function renderPieChart(data) {
  const rows = Array.isArray(data) ? data : [];
  if (!rows.length) return `<span style="color:var(--muted)">No data</span>`;

  const keys    = Object.keys(rows[0]);
  const labelKey = keys.find(k => typeof rows[0][k] === "string") || keys[0];
  const valKey   = keys.find(k => typeof rows[0][k] === "number") || keys[1];
  const total   = rows.reduce((s, r) => s + (Number(r[valKey]) || 0), 0) || 1;
  const SIZE = 120, R = 54, CX = SIZE / 2, CY = SIZE / 2;

  let angle = -Math.PI / 2;
  const slices = rows.map((r, i) => {
    const frac  = (Number(r[valKey]) || 0) / total;
    const start = angle;
    angle += frac * 2 * Math.PI;
    const end = angle;
    const x1 = CX + R * Math.cos(start), y1 = CY + R * Math.sin(start);
    const x2 = CX + R * Math.cos(end),   y2 = CY + R * Math.sin(end);
    const large = frac > 0.5 ? 1 : 0;
    const color = PIE_COLORS[i % PIE_COLORS.length];
    return { path: `M${CX},${CY} L${x1},${y1} A${R},${R} 0 ${large} 1 ${x2},${y2} Z`, color,
             label: r[labelKey], val: r[valKey] };
  });

  const paths = slices.map(s => `<path d="${s.path}" fill="${s.color}"/>`).join("");
  const legend = slices.map(s =>
    `<div class="pie-legend-row"><div class="pie-dot" style="background:${s.color}"></div>
     <span style="color:var(--text)">${escapeHtml(String(s.label))}</span>
     <span style="color:var(--muted);margin-left:auto">${escapeHtml(String(s.val))}</span></div>`
  ).join("");

  return `<div class="pie-wrap">
    <svg class="pie-svg" width="${SIZE}" height="${SIZE}" viewBox="0 0 ${SIZE} ${SIZE}">${paths}</svg>
    <div class="pie-legend">${legend}</div>
  </div>`;
}

function renderLineChart(data) {
  const rows = Array.isArray(data) ? data : [];
  if (!rows.length) return `<span style="color:var(--muted)">No data</span>`;

  const keys    = Object.keys(rows[0]);
  const labelKey = keys[0];
  const valKey   = keys.find(k => typeof rows[0][k] === "number") || keys[1];
  const W = 280, H = 80, PAD = { l: 36, r: 8, t: 8, b: 20 };
  const vals = rows.map(r => Number(r[valKey]) || 0);
  const min = Math.min(...vals), max = Math.max(...vals) || 1;
  const range = (max - min) || 1;
  const xStep = (W - PAD.l - PAD.r) / Math.max(rows.length - 1, 1);

  const pts = rows.map((r, i) => {
    const x = PAD.l + i * xStep;
    const y = PAD.t + (H - PAD.t - PAD.b) * (1 - (vals[i] - min) / range);
    return { x, y, label: r[labelKey], val: vals[i] };
  });

  const polyline = pts.map((p, i) => `${i ? "L" : "M"}${p.x},${p.y}`).join(" ");
  const area = `${polyline} L${pts.at(-1).x},${H - PAD.b} L${PAD.l},${H - PAD.b} Z`;

  const circles = pts.map(p =>
    `<circle cx="${p.x}" cy="${p.y}" r="3" fill="var(--accent)" stroke="var(--bg)" stroke-width="1.5">
       <title>${escapeHtml(String(p.label))}: ${p.val}</title></circle>`
  ).join("");

  const xLabels = pts.filter((_, i) => i % Math.ceil(pts.length / 5) === 0).map(p =>
    `<text x="${p.x}" y="${H - 4}" text-anchor="middle" fill="var(--muted)" font-size="9">
       ${escapeHtml(String(p.label))}</text>`
  ).join("");

  const yLabel = (v) => `<text x="${PAD.l - 4}" y="${PAD.t + (H - PAD.t - PAD.b) * (1 - (v - min)/range)}"
    text-anchor="end" dominant-baseline="middle" fill="var(--muted)" font-size="9">${v}</text>`;

  return `<svg width="100%" viewBox="0 0 ${W} ${H}" style="max-width:${W}px;display:block;margin-top:4px">
    <defs>
      <linearGradient id="lg" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="var(--accent)" stop-opacity=".25"/>
        <stop offset="100%" stop-color="var(--accent)" stop-opacity="0"/>
      </linearGradient>
    </defs>
    <path d="${area}" fill="url(#lg)"/>
    <path d="${polyline}" fill="none" stroke="var(--accent)" stroke-width="1.5"/>
    ${circles}
    ${xLabels}
    ${yLabel(min)} ${yLabel(max)}
  </svg>`;
}

function renderScatterChart(data) {
  // Fallback to table for scatter — complex to render without a library.
  return renderTable(data);
}

function renderResult(tc) {
  const { result, response_type, chart_type } = tc;
  if (!response_type || response_type === "text") return null;
  if (response_type === "table") return renderTable(result);
  if (response_type === "chart") {
    if (chart_type === "pie")     return renderPieChart(result);
    if (chart_type === "line")    return renderLineChart(result);
    if (chart_type === "scatter") return renderScatterChart(result);
    return renderBarChart(result); // default bar
  }
  return null;
}

// ── Tool-call accordion block ─────────────────────────────────────────────────

function buildToolBlock(tc) {
  const args = JSON.stringify(tc.arguments || {});
  const rt   = tc.response_type || "text";
  const ct   = tc.chart_type || "";
  const rtBadge = `<span class="badge ${rt}">${rt}${ct ? ` · ${ct}` : ""}</span>`;

  const vizHtml = renderResult(tc) || "";

  const el = document.createElement("div");
  el.className = "tc-block";
  el.innerHTML = `
    <div class="tc-header">
      <span>🔧</span>
      <code>${escapeHtml(tc.name)}(${escapeHtml(args)})</code>
      ${rtBadge}
      <span class="chevron">▾</span>
    </div>
    <div class="tc-body">
      ${vizHtml || `<pre style="margin:0;font-size:11px;color:var(--muted);white-space:pre-wrap">${escapeHtml(JSON.stringify(tc.result, null, 2))}</pre>`}
    </div>`;

  el.querySelector(".tc-header").addEventListener("click", function () {
    this.classList.toggle("open");
    el.querySelector(".tc-body").classList.toggle("open");
  });
  return el;
}

// ── Message DOM builder ───────────────────────────────────────────────────────

function addMsg(role, text, toolCalls) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;

  const roleEl = document.createElement("div");
  roleEl.className = "role";
  roleEl.textContent = role;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;

  wrap.appendChild(roleEl);
  wrap.appendChild(bubble);

  if (toolCalls && toolCalls.length) {
    toolCalls.forEach(tc => wrap.appendChild(buildToolBlock(tc)));
  }

  const box = $("messages");
  box.appendChild(wrap);
  box.scrollTop = box.scrollHeight;
}

// ── Send ──────────────────────────────────────────────────────────────────────

let sessionId = null;

export async function send() {
  const inp = $("chatInput");
  const text = inp.value.trim();
  if (!text) return;
  inp.value = "";
  addMsg("user", text);

  const btn = $("sendBtn");
  btn.disabled = true;
  try {
    const res = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId, message: text }),
    });
    sessionId = res.session_id;
    addMsg("assistant", res.reply, res.tool_calls);
  } catch (e) {
    addMsg("assistant", "⚠️ " + e.message);
  } finally {
    btn.disabled = false;
  }
}
