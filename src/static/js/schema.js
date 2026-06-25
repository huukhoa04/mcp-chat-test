/** Fetches and renders the queryable schema reference panel. */

import { api, escapeHtml, $ } from "./api.js";

const TYPE_COLOR = {
  integer: "#f59e0b",
  number:  "#fb923c",
  string:  "#7ee2a8",
  boolean: "#c084fc",
  object:  "#6ea8fe",
};

function typeChip(type) {
  const color = TYPE_COLOR[type] || "var(--muted)";
  return `<span class="schema-type" style="color:${color}">${escapeHtml(type)}</span>`;
}

function flagBadge(col) {
  const parts = [];
  if (col.primary_key) parts.push(`<span class="schema-flag pk">PK</span>`);
  if (col.foreign_key) parts.push(`<span class="schema-flag fk">FK</span>`);
  if (col.nullable)    parts.push(`<span class="schema-flag null">null</span>`);
  return parts.join("");
}

export async function loadSchema() {
  const container = $("schemaPanel");
  if (!container) return;

  try {
    const { models } = await api("/api/system/schema");
    container.innerHTML = models.map(m => `
      <div class="schema-model">
        <div class="schema-model-head">
          <span class="schema-alias">${escapeHtml(m.alias)}</span>
          <span class="schema-table">${escapeHtml(m.table)}</span>
        </div>
        <table class="schema-table-cols">
          <thead>
            <tr>
              <th>Column</th>
              <th>Type</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${m.columns.map(col => `
              <tr class="schema-col${col.primary_key ? " schema-col-pk" : ""}">
                <td class="schema-col-name">
                  <span class="schema-copy-btn" title="Copy to code" data-copy="${escapeHtml(col.name)}">
                    ${escapeHtml(col.name)}
                  </span>
                </td>
                <td>${typeChip(col.type)}</td>
                <td>${flagBadge(col)}</td>
              </tr>`).join("")}
          </tbody>
        </table>
        <div class="schema-snippet">
          <span class="schema-snippet-label">Quick use:</span>
          <code>db.scalars(select(${escapeHtml(m.alias)})).all()</code>
        </div>
      </div>`).join("");

    // Copy column name to code editor on click
    container.querySelectorAll(".schema-copy-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        const code = $("fCode");
        const name = btn.dataset.copy;
        const pos  = code.selectionStart;
        const val  = code.value;
        code.value = val.slice(0, pos) + name + val.slice(pos);
        code.focus();
        code.setSelectionRange(pos + name.length, pos + name.length);
      });
    });

  } catch (e) {
    container.innerHTML = `<p class="hint" style="color:var(--red)">Failed to load schema: ${escapeHtml(e.message)}</p>`;
  }
}
