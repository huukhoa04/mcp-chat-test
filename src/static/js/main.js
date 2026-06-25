/** Entry point: wires events and boots the app. */

import { $ } from "./api.js";
import { send } from "./chat.js";
import { addParam, validate, register, loadFunctions, onResponseTypeChange } from "./tools.js";
import { loadSchema } from "./schema.js";

// ── Chat ───────────────────────────────────────────────────────────────────────
$("sendBtn").addEventListener("click", send);
$("chatInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
});

// ── Tabs ───────────────────────────────────────────────────────────────────────
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
    tab.classList.add("active");
    document.getElementById(tab.dataset.panel).classList.add("active");
  });
});

// ── Register form ──────────────────────────────────────────────────────────────
$("addParamBtn").addEventListener("click", addParam);
$("validateBtn").addEventListener("click", validate);
$("registerBtn").addEventListener("click", register);
$("fResponseType").addEventListener("change", onResponseTypeChange);

// ── Boot ───────────────────────────────────────────────────────────────────────
loadFunctions();
loadSchema();
