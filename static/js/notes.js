import { api } from "./api.js";
import { renderMarkdown } from "./md.js";
import { $, $$, confirmModal, debounce, esc, relTime, toast } from "./ui.js";

export const NOTE_COLORS = { musgo: "#16a34a", arcilla: "#ea580c", mostaza: "#ca8a04", lago: "#0284c7", ciruela: "#9333ea" };
// [icono, título, tipo, token] — tipos: wrap, line, link, block, table, cmd. null = separador.
const FORMATS = [
  ["↶", "Deshacer (Ctrl+Z)", "cmd", "undo"], ["↷", "Rehacer (Ctrl+Y)", "cmd", "redo"], null,
  ["H₂", "Encabezado 2", "line", "## "], ["H₃", "Encabezado 3", "line", "### "], null,
  ["<b>B</b>", "Negrita (Ctrl+B)", "wrap", "**"], ["<i>I</i>", "Cursiva (Ctrl+I)", "wrap", "*"],
  ["<s>S</s>", "Tachado", "wrap", "~~"], ["<u>U</u>", "Subrayado (Ctrl+U)", "wrap", ["<u>", "</u>"]],
  ["<mark>H</mark>", "Resaltado", "wrap", "=="], null,
  ["🔗", "Enlace (Ctrl+K)", "link"], ["‹›", "Código en línea", "wrap", "`"], ["{ }", "Bloque de código", "block"], null,
  ["▦", "Tabla Markdown", "table"], ["☑", "Lista de tareas", "line", "- [ ] "], ["•≡", "Lista con viñetas", "line", "- "],
  ["1≡", "Lista numerada", "line", "1. "], ["❝", "Cita", "line", "> "],
];
const VIEWS = [["edit", "Editar"], ["split", "Dividir"], ["view", "Vista"]];

let root;
let notes = [];
let tabs = JSON.parse(localStorage.getItem("note-tabs") || "[]");
let activeId = null;
let viewMode = localStorage.getItem("note-view") || "split";
let query = "";
const collapsed = new Set();
const pending = new Map();

const byId = (id) => notes.find((n) => n.id === id);
const persistTabs = () => localStorage.setItem("note-tabs", JSON.stringify(tabs));

export function init() {
  root = $("#view-notas");
  root.innerHTML = `
    <div class="notes">
      <aside class="notes__side">
        <div class="ob-nav">
          <button class="icon-btn" id="note-new" title="Nueva nota (Ctrl+N)" aria-label="Nueva nota">✎</button>
          <button class="icon-btn" id="note-find" title="Buscar (Ctrl+O)" aria-label="Buscar">⌕</button>
          <button class="icon-btn" id="note-collapse" title="Contraer o expandir carpetas" aria-label="Contraer o expandir carpetas">⇕</button>
        </div>
        <div class="notes__search"><input type="search" id="note-search" placeholder="Buscar archivos…" aria-label="Buscar notas"></div>
        <nav class="tree" id="note-tree" aria-label="Explorador de notas"></nav>
        <div class="ob-vault">⌂ Apuntes<small id="note-total"></small></div>
      </aside>
      <div class="notes__main">
        <div class="tabs" id="note-tabs" role="tablist"></div>
        <div class="notes__pane" id="note-pane" style="display:flex;flex-direction:column;flex:1;min-height:0"></div>
      </div>
    </div>`;
  $("#note-new", root).addEventListener("click", createNote);
  $("#note-find", root).addEventListener("click", () => $("#note-search", root).focus());
  $("#note-collapse", root).addEventListener("click", () => {
    const folders = $$("#note-tree details", root);
    const open = !folders.some((d) => d.open);
    folders.forEach((d) => { d.open = open; collapsed[open ? "delete" : "add"](d.dataset.tag); });
  });
  $("#note-search", root).addEventListener("input", debounce((ev) => { query = ev.target.value.trim().toLowerCase(); renderTree(); }, 150));
  document.addEventListener("keydown", (ev) => {
    if (!root.classList.contains("is-active") || !(ev.ctrlKey || ev.metaKey)) return;
    const key = ev.key.toLowerCase();
    if (key === "n") { ev.preventDefault(); createNote(); }
    if (key === "o") { ev.preventDefault(); $("#note-search", root).focus(); }
  });
}

export async function load() {
  try {
    notes = await api.get("/api/notes");
  } catch (err) {
    return toast(err.message, "error");
  }
  tabs = tabs.filter((id) => byId(id));
  const fromHash = Number(location.hash.split("/")[1]);
  if (fromHash && byId(fromHash)) openNote(fromHash);
  else if (!byId(activeId)) activeId = tabs.at(-1) ?? null;
  renderTree();
  renderTabs();
  renderPane();
}

export function leave() { flushAll(); }

function renderTree() {
  const groups = new Map();
  for (const n of notes) {
    if (query && !`${n.title} ${n.body} ${n.tag}`.toLowerCase().includes(query)) continue;
    if (!groups.has(n.tag)) groups.set(n.tag, []);
    groups.get(n.tag).push(n);
  }
  const tree = $("#note-tree", root);
  if (!groups.size) {
    tree.innerHTML = `<p class="empty small">${query ? "Sin resultados." : "Crea tu primera nota."}</p>`;
    return;
  }
  tree.innerHTML = [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([tag, list]) => `
    <details data-tag="${esc(tag)}"${collapsed.has(tag) && !query ? "" : " open"}>
      <summary><span class="tree__folder-ico" style="--c:${NOTE_COLORS[list[0].color]}"></span>${esc(tag)}<span class="tree__count">${list.length}</span></summary>
      <div class="tree__children">${list.sort((a, b) => a.title.localeCompare(b.title)).map((n) =>
        `<button class="tree__note${n.id === activeId ? " is-active" : ""}" data-id="${n.id}" title="${esc(n.title)}">${esc(n.title)}</button>`).join("")}</div>
    </details>`).join("");
  $("#note-total", root).textContent = `${notes.length} notas`;
  $$(".tree__note", tree).forEach((b) => b.addEventListener("click", () => openNote(Number(b.dataset.id))));
  $$("details", tree).forEach((d) => d.addEventListener("toggle", () => { collapsed[d.open ? "delete" : "add"](d.dataset.tag); }));
}

function renderTabs() {
  const bar = $("#note-tabs", root);
  bar.innerHTML = tabs.map((id) => {
    const n = byId(id);
    return `<div class="tab${id === activeId ? " is-active" : ""}" role="tab" data-id="${id}" aria-selected="${id === activeId}">
      <span>${esc(n.title)}</span><button class="tab__x" data-close="${id}" aria-label="Cerrar pestaña">✕</button></div>`;
  }).join("") + `<button class="tab tab--new" id="tab-new" title="Nueva pestaña" aria-label="Nueva pestaña">＋</button>`;
  $$(".tab[data-id]", bar).forEach((t) => t.addEventListener("click", (ev) => {
    if (ev.target.dataset.close) closeTab(Number(ev.target.dataset.close));
    else openNote(Number(t.dataset.id));
  }));
  $("#tab-new", bar).addEventListener("click", () => { flushAll(); activeId = null; renderAll(); });
}

function renderAll() { renderTree(); renderTabs(); renderPane(); }

function openNote(id) {
  flushAll();
  if (!tabs.includes(id)) tabs.push(id);
  activeId = id;
  persistTabs();
  renderAll();
}

function closeTab(id) {
  flushAll();
  const i = tabs.indexOf(id);
  tabs.splice(i, 1);
  if (activeId === id) activeId = tabs[Math.min(i, tabs.length - 1)] ?? null;
  persistTabs();
  renderAll();
}

function renderPane() {
  const pane = $("#note-pane", root);
  const note = byId(activeId);
  if (!note) {
    pane.innerHTML = `
      <div class="launcher">
        <button data-act="new">✎ Nueva nota <kbd>Ctrl N</kbd></button>
        <button data-act="search">⌕ Ir a nota <kbd>Ctrl O</kbd></button>
        <button data-act="ai">✦ Resumir con IA</button>
        <button data-act="share">◌ Compartir en el chat</button>
      </div>`;
    const acts = {
      new: createNote,
      search: () => $("#note-search", root).focus(),
      ai: () => { location.hash = "inicio"; },
      share: () => { location.hash = "chat"; },
    };
    $$("[data-act]", pane).forEach((b) => b.addEventListener("click", acts[b.dataset.act]));
    return;
  }
  const stamp = (iso) => new Date(iso).toLocaleString("es", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
  pane.innerHTML = `
    <div class="ob-header">
      <span class="ob-crumbs"><span id="note-crumb-tag">${esc(note.tag)}</span><i>/</i><b id="note-crumb">${esc(note.title)}</b></span>
      <div class="segmented" role="group" aria-label="Modo de vista">${VIEWS.map(([k, l]) => `<button data-view="${k}" class="${k === viewMode ? "is-active" : ""}">${l}</button>`).join("")}</div>
      <button class="ob-btn" id="note-export-md" title="Descargar como Markdown">⤓ .md</button>
      <button class="ob-btn" id="note-export-pdf" title="Imprimir o guardar como PDF">⤓ .pdf</button>
      <button class="icon-btn" id="note-del" title="Eliminar nota" aria-label="Eliminar nota">🗑</button>
    </div>
    <div class="editor-bar" role="toolbar" aria-label="Formato">
      ${FORMATS.map((f, i) => f ? `<button class="icon-btn" data-fmt="${i}" title="${f[1]}" aria-label="${f[1]}">${f[0]}</button>` : `<span class="sep"></span>`).join("")}
    </div>
    <div class="editor-scroll">
      <div class="ob-doc">
        <input class="ob-title" id="note-title" maxlength="160" value="${esc(note.title)}" aria-label="Título">
        <details class="ob-props">
          <summary class="ob-props__title">Propiedades</summary>
          <div class="ob-prop"><span class="ob-prop__key"><i>#</i>tags</span>
            <span class="ob-prop__val"><span class="ob-tag">#<input id="note-tag" maxlength="40" value="${esc(note.tag)}" aria-label="Carpeta o etiqueta"></span></span></div>
          <div class="ob-prop"><span class="ob-prop__key"><i>◐</i>color</span>
            <span class="ob-prop__val ob-colors">${Object.entries(NOTE_COLORS).map(([c, hex]) =>
              `<label title="${c}" style="--c:${hex}"><input type="radio" name="note-color" value="${c}"${c === note.color ? " checked" : ""}><span></span></label>`).join("")}</span></div>
          <div class="ob-prop"><span class="ob-prop__key"><i>◷</i>creado</span><span class="ob-prop__val">${stamp(note.created_at)}</span></div>
          <div class="ob-prop"><span class="ob-prop__key"><i>✎</i>modificado</span><span class="ob-prop__val" id="note-modified">${stamp(note.updated_at)}</span></div>
        </details>
      </div>
      <div class="editor" data-mode="${viewMode}">
        <textarea id="note-body" spellcheck="true" placeholder="Escribe en Markdown…  ## Título, **negrita**, - [ ] tarea, [[otra nota]]">${esc(note.body)}</textarea>
        <div class="preview md" id="note-preview"></div>
      </div>
    </div>
    <div class="editor-status"><span id="note-saved"></span><span class="spacer"></span>
      <span id="note-words"></span><span id="note-chars"></span></div>`;

  const body = $("#note-body", pane);
  const refresh = () => {
    $("#note-preview", pane).innerHTML = renderMarkdown(body.value);
    const words = body.value.trim() ? body.value.trim().split(/\s+/).length : 0;
    $("#note-words", pane).textContent = `${words.toLocaleString("es")} palabras`;
    $("#note-chars", pane).textContent = `${body.value.length.toLocaleString("es")} caracteres`;
    autosize(body);
  };
  refresh();
  setSaved(note);
  body.addEventListener("input", () => { refresh(); queue(note.id, { body: body.value }); });
  body.addEventListener("keydown", (ev) => {
    if (!(ev.ctrlKey || ev.metaKey)) return;
    const k = ev.key.toLowerCase();
    const hot = { b: "Negrita", i: "Cursiva", u: "Subrayado", k: "Enlace" }[k];
    if (hot) { ev.preventDefault(); applyFormat(body, FORMATS.find((f) => f?.[1].startsWith(hot))); }
  });
  $("#note-title", pane).addEventListener("input", (ev) => {
    const title = ev.target.value.trim();
    if (title) { note.title = title; $("#note-crumb", pane).textContent = title; queue(note.id, { title }); renderTabsDebounced(); }
  });
  $("#note-title", pane).addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); body.focus(); } });
  $("#note-tag", pane).addEventListener("change", (ev) => {
    const tag = ev.target.value.trim().replace(/^#/, "").toLowerCase();
    if (!tag) { ev.target.value = note.tag; return; }
    note.tag = tag;
    ev.target.value = tag;
    $("#note-crumb-tag", pane).textContent = tag;
    queue(note.id, { tag });
    flush(note.id).then(renderTree);
  });
  $$("[name=note-color]", pane).forEach((r) => r.addEventListener("change", () => {
    note.color = r.value;
    queue(note.id, { color: note.color });
    flush(note.id).then(renderTree);
  }));
  $("#note-del", pane).addEventListener("click", () => removeNote(note));
  $("#note-export-md", pane).addEventListener("click", () => exportMarkdown(note));
  $("#note-export-pdf", pane).addEventListener("click", () => exportPdf(note));
  $$("[data-fmt]", pane).forEach((b) => b.addEventListener("click", () => { applyFormat(body, FORMATS[b.dataset.fmt]); }));
  $$("[data-view]", pane).forEach((b) => b.addEventListener("click", () => {
    viewMode = b.dataset.view;
    localStorage.setItem("note-view", viewMode);
    $(".editor", pane).dataset.mode = viewMode;
    $$("[data-view]", pane).forEach((x) => x.classList.toggle("is-active", x === b));
    autosize(body);
  }));
  $("#note-preview", pane).addEventListener("click", (ev) => {
    const link = ev.target.closest("[data-wikilink]");
    if (!link) return;
    const target = notes.find((n) => n.title.toLowerCase() === link.dataset.wikilink.toLowerCase());
    if (target) openNote(target.id);
    else toast(`No existe la nota «${link.dataset.wikilink}»`);
  });
}

const renderTabsDebounced = debounce(() => { renderTabs(); renderTree(); }, 400);

const TABLE = "\n| Columna 1 | Columna 2 | Columna 3 |\n| --- | --- | --- |\n| Celda | Celda | Celda |\n";
const LIST_PREFIX = /^(#{1,6}\s|[-*+]\s\[[ xX]\]\s|[-*+]\s|\d+[.)]\s|>\s?)/;

function autosize(area) {
  if (!area.isConnected) return;
  area.style.height = "auto";
  area.style.height = `${area.scrollHeight}px`;
}

function applyFormat(area, [, , kind, token]) {
  area.focus();
  if (kind === "cmd") { document.execCommand(token); area.dispatchEvent(new Event("input")); return; }
  const { selectionStart: s, selectionEnd: e, value } = area;
  const sel = value.slice(s, e);
  let insert, caretStart, caretEnd;
  if (kind === "wrap") {
    const [open, close] = Array.isArray(token) ? token : [token, token];
    const inner = sel || "texto";
    insert = `${open}${inner}${close}`;
    caretStart = s + open.length; caretEnd = caretStart + inner.length;
  } else if (kind === "line") {
    const lineStart = value.lastIndexOf("\n", s - 1) + 1;
    area.setSelectionRange(lineStart, e);
    // Sustituye el prefijo previo (encabezado, lista, cita) para no apilar "## ## ".
    insert = value.slice(lineStart, e).split("\n")
      .map((l, i) => (token === "1. " ? `${i + 1}. ` : token) + l.replace(LIST_PREFIX, "")).join("\n");
    caretStart = caretEnd = lineStart + insert.length;
  } else if (kind === "link") {
    insert = `[${sel || "texto"}](https://)`;
    caretStart = s + insert.length - 9; caretEnd = caretStart + 8;
  } else if (kind === "table") {
    insert = TABLE;
    caretStart = s + 3; caretEnd = caretStart + 9;
  } else {
    insert = `\n\`\`\`\n${sel}\n\`\`\`\n`;
    caretStart = caretEnd = s + 5 + sel.length;
  }
  document.execCommand("insertText", false, insert) || area.setRangeText(insert);
  area.setSelectionRange(caretStart, caretEnd);
  area.dispatchEvent(new Event("input"));
}

const fileName = (note) => (note.title.replace(/[\\/:*?"<>|]+/g, " ").trim() || "nota").slice(0, 120);

function exportMarkdown(note) {
  const text = `---\ntags: [${note.tag}]\ncreated: ${note.created_at}\n---\n\n# ${note.title}\n\n${note.body}\n`;
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown;charset=utf-8" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: `${fileName(note)}.md` });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function exportPdf(note) {
  const w = window.open("", "_blank");
  if (!w) return toast("Permite las ventanas emergentes para exportar a PDF", "error");
  w.document.write(`<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>${esc(fileName(note))}</title>
    <style>
      body { font: 15px/1.7 system-ui, -apple-system, "Segoe UI", sans-serif; color: #222; max-width: 780px; margin: 40px auto; padding: 0 24px; }
      h1 { font-size: 28px; margin: 0 0 .2em; } .meta { color: #888; font-size: 12px; margin-bottom: 24px; }
      pre { background: #f5f5f5; padding: 12px; border-radius: 6px; overflow: auto; } code { background: #f5f5f5; padding: 1px 4px; border-radius: 4px; }
      pre code { padding: 0; } blockquote { border-left: 3px solid #7c3aed; margin: .6em 0; padding: 2px 14px; color: #555; }
      table { border-collapse: collapse; margin: .8em 0; } th, td { border: 1px solid #ccc; padding: 5px 10px; } th { background: #f3f3f3; }
      mark { background: #fde68a; } li.task { list-style: none; margin-left: -1.3em; } .wikilink { color: #7c3aed; }
      @page { margin: 18mm; }
    </style></head><body>
    <h1>${esc(note.title)}</h1><div class="meta">#${esc(note.tag)} · ${new Date(note.updated_at).toLocaleString("es")}</div>
    ${renderMarkdown(note.body)}</body></html>`);
  w.document.close();
  w.focus();
  setTimeout(() => w.print(), 250);
}

function setSaved(note, state) {
  const label = $("#note-saved", root);
  if (!label || note.id !== activeId) return;
  if (!state) { const mod = $("#note-modified", root); if (mod) mod.textContent = new Date(note.updated_at).toLocaleString("es", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); }
  label.textContent = state === "saving" ? "Guardando…" : state === "error" ? "⚠ Sin guardar" : `Guardado · ${relTime(note.updated_at)}`;
}

function queue(id, patch) {
  const entry = pending.get(id) || { patch: {}, timer: null };
  Object.assign(entry.patch, patch);
  clearTimeout(entry.timer);
  entry.timer = setTimeout(() => flush(id), 700);
  pending.set(id, entry);
  const note = byId(id);
  if (patch.body !== undefined) note.body = patch.body;
  setSaved(note, "saving");
}

async function flush(id) {
  const entry = pending.get(id);
  if (!entry) return;
  pending.delete(id);
  clearTimeout(entry.timer);
  const note = byId(id);
  try {
    Object.assign(note, await api.patch(`/api/notes/${id}`, entry.patch));
    setSaved(note);
  } catch (err) {
    setSaved(note, "error");
    toast(err.message, "error");
  }
}

function flushAll() { for (const id of [...pending.keys()]) flush(id); }

async function createNote() {
  try {
    const note = await api.post("/api/notes", { title: "Sin título", body: "", tag: "general" });
    notes.push(note);
    if (viewMode === "view") viewMode = "split";
    openNote(note.id);
    const title = $("#note-title", root);
    title?.focus();
    title?.select();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function removeNote(note) {
  if (!(await confirmModal(`Se eliminará «${note.title}».`))) return;
  try {
    pending.delete(note.id);
    await api.del(`/api/notes/${note.id}`);
    notes = notes.filter((n) => n.id !== note.id);
    closeTab(note.id);
    toast("Nota eliminada");
  } catch (err) {
    toast(err.message, "error");
  }
}
