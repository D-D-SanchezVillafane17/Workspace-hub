import { api } from "./api.js";
import { renderMarkdown } from "./md.js";
import { $, $$, avatarStyle, confirmModal, debounce, esc, initials, openModal, relTime, toast } from "./ui.js";

const FILE_COLORS = { pdf: "#dc2626", doc: "#2563eb", docx: "#2563eb", xls: "#16a34a", xlsx: "#16a34a", ppt: "#ea580c", pptx: "#ea580c" };

let root;
let me;
let data = { friends: [], incoming: [], outgoing: [] };
let current = null;
let messages = [];
let tab = "chat";
let pollTimer = null;
let listTimer = null;

const ext = (name) => (name.split(".").pop() || "").toLowerCase();
const size = (b) => b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(0)} KB` : `${(b / 1048576).toFixed(1)} MB`;
const avatar = (u, cls = "") => `<span class="avatar ${cls}" style="${avatarStyle(u.username)}">${esc(initials(u.display_name || u.username))}</span>`;

export function init(user) {
  me = user;
  root = $("#view-chat");
  root.innerHTML = `
    <div class="chat">
      <aside class="chat__side">
        <header><h3>Chat</h3><button class="icon-btn" id="chat-add" title="Agregar contacto" aria-label="Agregar contacto">＋</button></header>
        <div class="chat__search">
          <input type="search" id="chat-q" placeholder="Buscar @usuario…" aria-label="Buscar usuarios" autocomplete="off">
          <div class="chat__results" id="chat-results" hidden></div>
        </div>
        <div class="chat__list" id="chat-list"></div>
      </aside>
      <section class="chat__main" id="chat-main"></section>
    </div>`;
  const q = $("#chat-q", root);
  $("#chat-add", root).addEventListener("click", () => q.focus());
  q.addEventListener("input", debounce(search, 250));
  q.addEventListener("blur", () => setTimeout(() => { $("#chat-results", root).hidden = true; }, 200));
  renderMain();
}

export async function load() {
  await refreshList();
  clearInterval(listTimer);
  listTimer = setInterval(refreshList, 10000);
  if (current) startPolling();
}

export function leave() {
  clearInterval(pollTimer);
  clearInterval(listTimer);
}

async function refreshList() {
  try {
    data = await api.get("/api/friends");
  } catch (err) {
    return toast(err.message, "error");
  }
  if (current) current = data.friends.find((f) => f.id === current.id) || null;
  renderList();
}

function renderList() {
  const contact = (f, extra = "", status = "") => `
    <button class="contact${current?.id === f.id ? " is-active" : ""}${f.unread ? " unread" : ""}" data-friend="${f.id}">
      <span class="avatar-wrap">${avatar(f)}<span class="presence${status ? " presence--away" : ""}"></span></span>
      <span class="contact__txt"><strong>${esc(f.display_name || f.username)}</strong>
        <small>${f.unread ? `${f.unread} mensaje${f.unread > 1 ? "s" : ""} nuevo${f.unread > 1 ? "s" : ""}` : status || `@${esc(f.username)}`}</small></span>
      ${f.unread ? `<span class="nav__badge">${f.unread}</span>` : extra}
    </button>`;
  let html = "";
  if (data.incoming.length) {
    html += `<div class="chat__group">Solicitudes</div>` + data.incoming.map((f) => `
      <div class="contact"><span class="avatar-wrap">${avatar(f)}</span>
        <span class="contact__txt"><strong>${esc(f.display_name || f.username)}</strong><small>@${esc(f.username)} quiere conectar</small></span>
        <button class="icon-btn" data-accept="${f.id}" title="Aceptar" aria-label="Aceptar">✓</button>
        <button class="icon-btn" data-decline="${f.id}" title="Rechazar" aria-label="Rechazar">✕</button></div>`).join("");
  }
  html += `<div class="chat__group">Contactos</div>`;
  html += data.friends.length ? data.friends.map((f) => contact(f)).join("") : `<p class="muted small" style="padding:0 8px">Busca a alguien por su @usuario para empezar.</p>`;
  if (data.outgoing.length) {
    html += `<div class="chat__group">Pendientes</div>` + data.outgoing.map((f) => `
      <div class="contact"><span class="avatar-wrap">${avatar(f)}<span class="presence presence--away"></span></span>
        <span class="contact__txt"><strong>${esc(f.display_name || f.username)}</strong><small>Invitación enviada</small></span>
        <button class="icon-btn" data-decline="${f.id}" title="Cancelar invitación" aria-label="Cancelar">✕</button></div>`).join("");
  }
  const list = $("#chat-list", root);
  list.innerHTML = html;
  $$("[data-friend]", list).forEach((b) => b.addEventListener("click", () => openChat(Number(b.dataset.friend))));
  $$("[data-accept]", list).forEach((b) => b.addEventListener("click", () => act(api.post(`/api/friends/${b.dataset.accept}/accept`), "Contacto agregado")));
  $$("[data-decline]", list).forEach((b) => b.addEventListener("click", () => act(api.del(`/api/friends/${b.dataset.decline}`))));
}

async function act(promise, ok) {
  try { await promise; if (ok) toast(ok); } catch (err) { toast(err.message, "error"); }
  refreshList();
}

async function search(ev) {
  const q = ev.target.value.trim().replace(/^@/, "");
  const box = $("#chat-results", root);
  if (q.length < 2) { box.hidden = true; return; }
  let people = [];
  try { people = await api.get(`/api/campers?q=${encodeURIComponent(q)}`); } catch (err) { return toast(err.message, "error"); }
  const btn = { ninguna: ["add", "Agregar"], recibida: ["accept", "Aceptar"], enviada: ["", "Pendiente"], amigos: ["open", "Abrir"] };
  box.innerHTML = people.length ? people.map((p) => {
    const [kind, label] = btn[p.relation];
    return `<div class="contact">${avatar(p, "avatar--sm")}<span class="contact__txt"><strong>${esc(p.display_name || p.username)}</strong><small>@${esc(p.username)}</small></span>
      ${kind ? `<button class="btn btn--sm" data-k="${kind}" data-id="${p.id}" data-u="${esc(p.username)}">${label}</button>` : `<span class="muted small">${label}</span>`}</div>`;
  }).join("") : `<p class="muted small" style="padding:10px">Nadie con ese usuario.</p>`;
  box.hidden = false;
  $$("[data-k]", box).forEach((b) => b.addEventListener("mousedown", (e) => {
    e.preventDefault();
    box.hidden = true;
    ev.target.value = "";
    if (b.dataset.k === "add") act(api.post("/api/friends", { username: b.dataset.u }), "Invitación enviada");
    if (b.dataset.k === "accept") act(api.post(`/api/friends/${b.dataset.id}/accept`), "Contacto agregado");
    if (b.dataset.k === "open") openChat(Number(b.dataset.id));
  }));
}

async function openChat(id) {
  current = data.friends.find((f) => f.id === id);
  if (!current) return;
  messages = [];
  tab = "chat";
  renderList();
  renderMain();
  await poll();
  startPolling();
  refreshList();
}

function startPolling() {
  clearInterval(pollTimer);
  pollTimer = setInterval(poll, 2500);
}

async function poll() {
  if (!current) return;
  const friendId = current.id;
  try {
    const fresh = await api.get(`/api/chat/${friendId}?after=${messages.at(-1)?.id || 0}`);
    if (current?.id !== friendId || !fresh.length) return;
    messages.push(...fresh.filter((m) => !messages.some((x) => x.id === m.id)));
    renderThread();
  } catch { /* reintento en el siguiente ciclo */ }
}

function renderMain() {
  const main = $("#chat-main", root);
  if (!current) {
    main.innerHTML = `<div class="empty" style="margin:auto"><h3>Tus conversaciones</h3><p>Elige un contacto para chatear, compartir archivos o enviar apuntes.</p></div>`;
    return;
  }
  main.innerHTML = `
    <header class="chat__head">
      ${avatar(current)}
      <div><h3>${esc(current.display_name || current.username)}</h3><small class="muted">@${esc(current.username)}</small></div>
      <nav class="chat__tabs"><button data-tab="chat" class="${tab === "chat" ? "is-active" : ""}">Chat</button><button data-tab="files" class="${tab === "files" ? "is-active" : ""}">Archivos</button></nav>
      <span class="spacer"></span>
      <button class="icon-btn" id="chat-remove" title="Eliminar contacto" aria-label="Eliminar contacto">⋯</button>
    </header>
    <div class="thread" id="thread" ${tab === "chat" ? "" : "hidden"}></div>
    <div class="files" id="files" ${tab === "files" ? "" : "hidden"}></div>
    <form class="composer" id="composer" ${tab === "chat" ? "" : "hidden"}>
      <textarea name="body" rows="1" maxlength="2000" placeholder="Escribe un mensaje"></textarea>
      <div class="composer__bar">
        <button type="button" class="icon-btn" id="chat-attach" title="Adjuntar archivo (máx. 10 MB)" aria-label="Adjuntar archivo">📎</button>
        <button type="button" class="icon-btn" id="chat-note" title="Compartir apunte" aria-label="Compartir apunte">▤</button>
        <input type="file" id="chat-file" hidden accept="image/*,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.md,.csv">
        <span class="spacer"></span>
        <button class="btn btn--primary btn--sm">Enviar ➤</button>
      </div>
    </form>`;
  $$("[data-tab]", main).forEach((b) => b.addEventListener("click", () => { tab = b.dataset.tab; renderMain(); }));
  $("#chat-remove", main).addEventListener("click", async () => {
    if (!(await confirmModal(`Dejarás de ser contacto de @${current.username}.`, "Eliminar contacto"))) return;
    const id = current.id;
    current = null;
    clearInterval(pollTimer);
    renderMain();
    act(api.del(`/api/friends/${id}`), "Contacto eliminado");
  });
  const form = $("#composer", main);
  form.body.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); form.requestSubmit(); } });
  form.body.addEventListener("input", () => { form.body.style.height = "auto"; form.body.style.height = `${form.body.scrollHeight}px`; });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = form.body.value.trim();
    if (!body) return;
    form.body.value = "";
    await send(api.post(`/api/chat/${current.id}`, { body }));
  });
  $("#chat-attach", main).addEventListener("click", () => $("#chat-file", main).click());
  $("#chat-file", main).addEventListener("change", async (ev) => {
    const file = ev.target.files[0];
    ev.target.value = "";
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("caption", form.body.value.trim());
    form.body.value = "";
    await send(api.post(`/api/chat/${current.id}/file`, fd));
  });
  $("#chat-note", main).addEventListener("click", pickNote);
  renderThread();
}

async function send(promise) {
  try {
    const msg = await promise;
    if (!messages.some((m) => m.id === msg.id)) messages.push(msg);
    renderThread();
  } catch (err) {
    toast(err.message, "error");
  }
}

function attachment(m) {
  const f = m.file;
  if (f.is_image) return `<img class="attach-img" src="${esc(f.url)}" alt="${esc(f.name)}" data-zoom="${esc(f.url)}">`;
  const e = ext(f.name);
  return `<div class="attach"><span class="attach__ico" style="background:${FILE_COLORS[e] || "#64748b"}">${esc(e.toUpperCase().slice(0, 4))}</span>
    <span class="attach__txt"><strong>${esc(f.name)}</strong><small class="muted">${size(f.size)}</small></span>
    <a class="icon-btn" href="${esc(f.url)}" download="${esc(f.name)}" title="Descargar" aria-label="Descargar">⤓</a></div>`;
}

function sharedNote(m) {
  return `<div class="shared-note"><div class="toolbar"><span class="badge badge--accent">Apunte</span><span class="chip mono">#${esc(m.note.tag)}</span></div>
    <strong>${esc(m.note.title)}</strong><div class="md">${renderMarkdown(m.note.body)}</div>
    <div class="toolbar"><button type="button" class="btn btn--sm" data-read="${m.id}">Leer completo</button>
    ${m.mine ? "" : `<button type="button" class="btn btn--sm btn--primary" data-save="${m.id}">Guardar en mis notas</button>`}</div></div>`;
}

function renderThread() {
  const thread = $("#thread", root);
  const files = $("#files", root);
  if (!thread) return;
  const atBottom = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 80;
  thread.innerHTML = messages.length ? messages.map((m, i) => {
    const prev = messages[i - 1];
    const grouped = prev && prev.sender_id === m.sender_id && new Date(m.created_at) - new Date(prev.created_at) < 300000;
    const who = m.mine ? me : current;
    return `<div class="msg${m.mine ? " msg--mine" : ""}${grouped ? " grouped" : ""}">
      ${avatar(who, "avatar--sm")}
      <div class="msg__body">
        <span class="msg__meta">${m.mine ? "" : `${esc(who.display_name || who.username)} · `}${relTime(m.created_at)}</span>
        ${m.file ? attachment(m) : ""}${m.note ? sharedNote(m) : ""}
        ${m.body ? `<div class="bubble">${esc(m.body)}</div>` : ""}
      </div></div>`;
  }).join("") : `<div class="empty" style="margin:auto">Saluda a ${esc(current.display_name || current.username)} 👋</div>`;
  if (atBottom || messages.at(-1)?.mine) thread.scrollTop = thread.scrollHeight;

  $$("[data-zoom]", thread).forEach((img) => img.addEventListener("click", () =>
    openModal({ title: img.alt, body: `<img class="lightbox" src="${esc(img.dataset.zoom)}" alt="">`, wide: true,
      actions: [{ label: "Descargar", onClick: () => { const a = document.createElement("a"); a.href = img.dataset.zoom; a.download = img.alt; a.click(); } }] })));
  $$("[data-read]", thread).forEach((b) => b.addEventListener("click", () => {
    const m = messages.find((x) => x.id === Number(b.dataset.read));
    openModal({ title: m.note.title, body: `<div class="md">${renderMarkdown(m.note.body)}</div>`, wide: true });
  }));
  $$("[data-save]", thread).forEach((b) => b.addEventListener("click", async () => {
    try {
      await api.post(`/api/chat/messages/${b.dataset.save}/save-note`);
      toast("Guardado en tus notas");
      b.disabled = true;
    } catch (err) { toast(err.message, "error"); }
  }));

  const shared = messages.filter((m) => m.file).reverse();
  files.innerHTML = shared.length ? `<table><thead><tr><th>Nombre</th><th>Compartido por</th><th>Fecha</th><th>Tamaño</th><th></th></tr></thead><tbody>
    ${shared.map((m) => `<tr><td><span class="chip mono">${esc(ext(m.file.name).toUpperCase())}</span> ${esc(m.file.name)}</td>
      <td>${m.mine ? "Tú" : esc(current.display_name || current.username)}</td><td>${relTime(m.created_at)}</td><td>${size(m.file.size)}</td>
      <td><a class="btn btn--sm" href="${esc(m.file.url)}" ${m.file.is_image ? 'target="_blank" rel="noopener"' : `download="${esc(m.file.name)}"`}>${m.file.is_image ? "Ver" : "Descargar"}</a></td></tr>`).join("")}
    </tbody></table>` : `<div class="empty">Todavía no se han compartido archivos.</div>`;
}

async function pickNote() {
  let notes = [];
  try { notes = await api.get("/api/notes"); } catch (err) { return toast(err.message, "error"); }
  if (!notes.length) return toast("Aún no tienes notas para compartir");
  openModal({
    title: "Compartir apunte",
    body: `<input type="search" id="pick-q" placeholder="Filtrar notas…">
      <div id="pick-list" style="display:grid;gap:4px;max-height:320px;overflow:auto">${notes.map((n) => `
        <label class="contact" data-t="${esc(n.title.toLowerCase())}"><input type="radio" name="note" value="${n.id}" required>
        <span class="contact__txt"><strong>${esc(n.title)}</strong><small class="mono">#${esc(n.tag)} · ${relTime(n.updated_at)}</small></span></label>`).join("")}</div>`,
    submit: "Compartir",
    onSubmit: (form) => send(api.post(`/api/chat/${current.id}/note/${form.note.value}`)),
  });
  $("#pick-q").addEventListener("input", (ev) => {
    const q = ev.target.value.toLowerCase();
    $$("#pick-list [data-t]").forEach((l) => { l.hidden = !l.dataset.t.includes(q); });
  });
}
