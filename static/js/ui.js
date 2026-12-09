export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ESC[c]);

export function toast(message, type = "info") {
  const node = document.createElement("div");
  node.className = `toast toast--${type}`;
  node.textContent = message;
  $("#toasts").append(node);
  setTimeout(() => node.remove(), type === "error" ? 9000 : 3600);
}

export function initials(name) {
  return String(name || "?").trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";
}

const HUES = [243, 199, 330, 160, 25, 280, 12, 95];
export function hue(seed) {
  let h = 0;
  for (const ch of String(seed)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return HUES[h % HUES.length];
}
export const avatarStyle = (seed) => `background:hsl(${hue(seed)} 62% 52%)`;

export function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

export const pad = (n) => String(n).padStart(2, "0");
export const isoDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const parseDate = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };

export function relTime(iso) {
  const d = new Date(iso);
  const diff = (Date.now() - d) / 1000;
  if (diff < 60) return "ahora";
  if (diff < 3600) return `hace ${Math.floor(diff / 60)} min`;
  if (d.toDateString() === new Date().toDateString()) return d.toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit" });
  return d.toLocaleDateString("es", { day: "numeric", month: "short" });
}

/**
 * Abre el diálogo genérico. `onSubmit(form)` puede lanzar para mantenerlo abierto.
 * `actions`: botones extra [{label, className, onClick}] que cierran el diálogo al terminar.
 */
export function openModal({ title, body, submit = "Guardar", onSubmit, actions = [], wide = false }) {
  const dialog = $("#modal");
  const form = $("#modal-form");
  $("#modal-title").textContent = title;
  $("#modal-body").innerHTML = body;
  dialog.style.maxWidth = wide ? "min(760px, calc(100vw - 32px))" : "";
  const foot = $("#modal-foot");
  foot.innerHTML = "";
  for (const action of actions) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `btn ${action.className || ""}`;
    btn.textContent = action.label;
    btn.onclick = async () => {
      try { await action.onClick(form); dialog.close(); } catch (err) { toast(err.message, "error"); }
    };
    foot.append(btn);
  }
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "btn";
  cancel.textContent = onSubmit ? "Cancelar" : "Cerrar";
  cancel.onclick = () => dialog.close();
  foot.append(cancel);
  if (onSubmit) {
    const ok = document.createElement("button");
    ok.className = "btn btn--primary";
    ok.textContent = submit;
    foot.append(ok);
  }
  form.onsubmit = async (ev) => {
    if (ev.submitter?.value === "cancel") return;
    ev.preventDefault();
    if (!onSubmit || !form.reportValidity()) return;
    try { await onSubmit(form); dialog.close(); } catch (err) { toast(err.message, "error"); }
  };
  dialog.showModal();
  form.querySelector("input:not([type=hidden]), textarea, select")?.focus();
  return form;
}

export const closeModal = () => $("#modal").close();

export function confirmModal(message, label = "Eliminar") {
  return new Promise((resolve) => {
    const dialog = $("#modal");
    openModal({ title: "¿Seguro?", body: `<p>${esc(message)}</p>`, submit: label, onSubmit: () => resolve(true) });
    dialog.addEventListener("close", () => resolve(false), { once: true });
  });
}

export const emit = (name, detail) => document.dispatchEvent(new CustomEvent(name, { detail }));
