// Cuaderno de notas de campo: índice, separadores de tela y búsqueda instantánea.
import { api } from "./api.js";
import { el, toast } from "./ui.js";

const state = { notes: [], tags: [], activeId: null, query: "", tag: "" };
const $ = (id) => document.getElementById(id);

function highlight(text, query) {
  const words = query.trim().split(/\s+/).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return [text];
  const re = new RegExp(`(${words.join("|")})`, "gi");
  return text.split(re).map((part, i) => (i % 2 ? el("mark", {}, part) : part));
}

function snippet(body, query) {
  const flat = body.replace(/\s+/g, " ");
  const word = query.trim().split(/\s+/)[0];
  if (!word) return flat.slice(0, 70);
  const at = flat.toLowerCase().indexOf(word.toLowerCase());
  if (at < 0) return flat.slice(0, 70);
  const from = Math.max(0, at - 25);
  return `${from ? "…" : ""}${flat.slice(from, from + 80)}…`;
}

function renderIndex() {
  const list = $("note-index");
  if (!state.notes.length) {
    list.replaceChildren(el("li", { class: "note-index__empty" }, state.query ? "Ninguna hoja menciona eso…" : "Cuaderno en blanco. ¡Estrena una hoja!"));
    return;
  }
  list.replaceChildren(...state.notes.map((n) => el("li", {},
    el("button", {
      type: "button",
      class: `note-index__item tab-${n.color}${n.id === state.activeId ? " is-active" : ""}`,
      dataset: { id: n.id },
    },
      el("span", { class: "note-index__title" }, highlight(n.title, state.query)),
      el("span", { class: "note-index__meta" }, `#${n.tag} · ${new Date(n.updated_at).toLocaleDateString("es", { day: "numeric", month: "short" })}`),
      state.query ? el("span", { class: "note-index__meta" }, highlight(snippet(n.body, state.query), state.query)) : null,
    ))));
}

function renderTabs() {
  const tabs = [{ tag: "", count: state.tags.reduce((a, t) => a + t.count, 0), color: "mostaza", label: "Todas" }, ...state.tags];
  $("note-tabs").replaceChildren(...tabs.map((t) => el("button", {
    type: "button",
    class: `fabric-tab tab-${t.color}${t.tag === state.tag ? " is-active" : ""}`,
    dataset: { tag: t.tag },
  }, t.label ?? t.tag, " ", el("small", {}, `(${t.count})`))));
  $("tag-list").replaceChildren(...state.tags.map((t) => el("option", { value: t.tag })));
}

function fillEditor(note) {
  const form = $("note-editor");
  const data = note ?? { title: "", body: "", tag: state.tag || "general", color: "musgo", paper: "rayado" };
  form.title.value = data.title;
  form.body.value = data.body;
  form.tag.value = data.tag;
  form.color.value = data.color;
  form.paper.value = data.paper;
  setPaper(data.paper);
  $("btn-delete-note").hidden = !note;
  $("note-stamp").textContent = note
    ? `Escrita el ${new Date(note.created_at).toLocaleDateString("es", { day: "numeric", month: "long", year: "numeric" })}`
    : "Hoja nueva";
}

function setPaper(paper) {
  const page = $("note-page");
  page.classList.toggle("note-page--grid", paper === "cuadriculado");
  page.classList.toggle("note-page--ruled", paper !== "cuadriculado");
}

function select(id, note = null) {
  const found = note ?? state.notes.find((n) => n.id === id) ?? null;
  state.activeId = found ? found.id : null;
  fillEditor(found);
  renderIndex();
}

async function loadNotes() {
  const params = new URLSearchParams();
  if (state.query.trim()) params.set("q", state.query.trim());
  if (state.tag) params.set("tag", state.tag);
  state.notes = await api.get(`/api/notes?${params}`);
  renderIndex();
}

export async function load() {
  try {
    state.tags = await api.get("/api/notes/tags");
    renderTabs();
    await loadNotes();
    if (state.activeId === null && state.notes.length) select(state.notes[0].id);
    else if (!state.notes.length && state.activeId === null) fillEditor(null);
  } catch (err) {
    toast(`No se pudo abrir el cuaderno: ${err.message}`, "error");
  }
}

export function init() {
  const form = $("note-editor");
  let timer;
  $("note-search").addEventListener("input", (ev) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.query = ev.target.value;
      loadNotes().catch((err) => toast(err.message, "error"));
    }, 150);
  });
  $("note-index").addEventListener("click", (ev) => {
    const item = ev.target.closest(".note-index__item");
    if (item) select(Number(item.dataset.id));
  });
  $("note-tabs").addEventListener("click", (ev) => {
    const tab = ev.target.closest(".fabric-tab");
    if (!tab) return;
    state.tag = tab.dataset.tag;
    renderTabs();
    loadNotes().catch((err) => toast(err.message, "error"));
  });
  $("btn-new-note").addEventListener("click", () => {
    state.activeId = null;
    fillEditor(null);
    renderIndex();
    form.title.focus();
  });
  form.paper.addEventListener("change", () => setPaper(form.paper.value));
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const payload = Object.fromEntries(new FormData(form).entries());
    try {
      const saved = state.activeId
        ? await api.patch(`/api/notes/${state.activeId}`, payload)
        : await api.post("/api/notes", payload);
      state.activeId = saved.id;
      toast("Hoja guardada ✎");
      await load();
      select(saved.id, saved);
    } catch (err) {
      toast(err.message, "error");
    }
  });
  $("btn-delete-note").addEventListener("click", async () => {
    if (!state.activeId || !window.confirm("¿Arrancar esta hoja del cuaderno?")) return;
    try {
      await api.del(`/api/notes/${state.activeId}`);
      state.activeId = null;
      toast("Hoja arrancada");
      await load();
    } catch (err) {
      toast(err.message, "error");
    }
  });
  return load();
}
