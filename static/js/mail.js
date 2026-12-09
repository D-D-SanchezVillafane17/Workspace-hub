import { api } from "./api.js";
import { $, $$, avatarStyle, esc, initials, relTime } from "./ui.js";

const FILTERS = { todos: "Todos", universidad: "Universidad", importantes: "Importantes", no_leidos: "No leídos" };
let root;
let filter = "todos";

export function init() {
  root = $("#view-correo");
  root.innerHTML = `
    <div class="page">
      <div class="page__head"><div><h1>Bandeja de entrada</h1><p class="muted" id="mail-account"></p></div>
        <span class="spacer"></span><button class="btn" id="mail-refresh">↻ Actualizar</button><a class="btn" href="#ajustes">⚙ Configurar</a></div>
      <div class="toolbar">${Object.entries(FILTERS).map(([k, l]) => `<button class="pill" data-filter="${k}">${l}</button>`).join("")}</div>
      <div class="card mail" id="mail-list"></div>
    </div>`;
  $$("[data-filter]", root).forEach((b) => b.addEventListener("click", () => { filter = b.dataset.filter; load(); }));
  $("#mail-refresh", root).addEventListener("click", load);
}

export async function load() {
  $$("[data-filter]", root).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.filter === filter)));
  const list = $("#mail-list", root);
  const status = await api.get("/api/mail").catch(() => ({ connected: false }));
  if (!status.connected) {
    $("#mail-account", root).textContent = "Sin cuenta conectada";
    list.innerHTML = `<div class="empty"><h3>Conecta tu correo</h3><p>Usa una contraseña de aplicación de Gmail u Outlook. Se guarda cifrada.</p>
      <a class="btn btn--primary" href="#ajustes">Conectar cuenta</a></div>`;
    return;
  }
  $("#mail-account", root).textContent = status.email;
  list.innerHTML = `<div class="empty">Cargando correos…</div>`;
  const wanted = filter;
  try {
    const inbox = await api.get(`/api/mail/inbox?filter=${wanted}`);
    if (wanted !== filter) return;
    list.innerHTML = inbox.messages.length ? inbox.messages.map((m) => `
      <div class="mail__row${m.unread ? " unread" : ""}">
        <span class="avatar avatar--sm" style="${avatarStyle(m.sender_email)}">${esc(initials(m.sender || m.sender_email))}</span>
        <span class="mail__from" title="${esc(m.sender_email)}">${esc(m.sender || m.sender_email)}</span>
        <span class="mail__subj">${esc(m.subject || "(sin asunto)")}</span>
        <span class="mail__date">${m.university ? `<span class="badge badge--accent">Uni</span>` : ""}${m.important ? `<span class="badge">★</span>` : ""}${m.date ? relTime(m.date) : ""}</span>
      </div>`).join("") : `<div class="empty">No hay correos en «${FILTERS[wanted]}».</div>`;
  } catch (err) {
    list.innerHTML = `<div class="empty"><p>${esc(err.message)}</p><a class="btn" href="#ajustes">Revisar configuración</a></div>`;
  }
}
