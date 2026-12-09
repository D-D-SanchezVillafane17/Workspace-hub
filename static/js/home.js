import { api } from "./api.js";
import { KINDS } from "./calendar.js";
import { renderMarkdown } from "./md.js";
import { $, $$, esc, isoDate, parseDate, relTime, toast } from "./ui.js";

const MODES = {
  explicar: { label: "Explicar un tema", hint: "¿Qué tema quieres entender hoy?" },
  resumir: { label: "Resumir mis notas", hint: "Opcional: en qué enfocar el resumen…" },
  ayuda: { label: "Ayuda universitaria", hint: "Describe tu tarea, duda o examen…" },
};
const PROVIDERS = { local: "Modo local", anthropic: "Anthropic", openai: "OpenAI", gemini: "Gemini" };
const DAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
let root;
let mode = "explicar";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Buenos días" : h < 19 ? "Buenas tardes" : "Buenas noches";
}

export function init(user) {
  root = $("#view-inicio");
  root.innerHTML = `
    <div class="home">
      <div class="home__hello">
        <h1>${greeting()}, ${esc(user.display_name || user.username)}</h1>
        <p class="muted">Pregunta a tu guía de estudio o retoma donde lo dejaste.</p>
      </div>
      <form class="card prompt" id="ai-form">
        <textarea name="prompt" maxlength="4000" placeholder="${MODES.explicar.hint}"></textarea>
        <div class="prompt__bar">
          ${Object.entries(MODES).map(([k, m]) =>
            `<button type="button" class="pill" data-mode="${k}" aria-pressed="${k === mode}">${m.label}</button>`).join("")}
          <select name="tag" hidden aria-label="Etiqueta a resumir"><option value="">Todas las etiquetas</option></select>
          <span class="spacer"></span>
          <span class="badge" id="ai-provider"></span>
          <button class="btn btn--primary" id="ai-send">Enviar ↵</button>
        </div>
      </form>
      <div id="ai-answer"></div>
      <div class="quick">
        <a class="card" href="#horario"><span class="eyebrow">Hoy en clase</span><ul class="quick__list" id="q-today"></ul></a>
        <a class="card" href="#calendario"><span class="eyebrow">Próximos 14 días</span><ul class="quick__list" id="q-events"></ul></a>
        <a class="card" href="#notas"><span class="eyebrow">Notas recientes</span><ul class="quick__list" id="q-notes"></ul></a>
      </div>
    </div>`;
  const form = $("#ai-form", root);
  $$("[data-mode]", form).forEach((btn) => btn.addEventListener("click", () => setMode(btn.dataset.mode)));
  form.prompt.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); form.requestSubmit(); }
  });
  form.addEventListener("submit", ask);
}

function setMode(next) {
  mode = next;
  const form = $("#ai-form", root);
  $$("[data-mode]", form).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === next)));
  form.prompt.placeholder = MODES[next].hint;
  form.tag.hidden = next !== "resumir";
  form.prompt.focus();
}

async function ask(ev) {
  ev.preventDefault();
  const form = ev.target;
  const prompt = form.prompt.value.trim();
  if (mode !== "resumir" && !prompt) return form.prompt.focus();
  const button = $("#ai-send", root);
  const out = $("#ai-answer", root);
  button.disabled = true;
  out.innerHTML = `<div class="card answer"><span class="muted">Pensando…</span></div>`;
  try {
    const res = await api.post("/api/ai/ask", { mode, prompt, tag: form.tag.value || null });
    out.innerHTML = `
      <article class="card answer">
        <div class="toolbar"><span class="badge badge--accent">${esc(MODES[mode].label)}</span>
          <span class="muted small">${esc(PROVIDERS[res.provider] || res.provider)}${res.model ? ` · ${esc(res.model)}` : ""}</span></div>
        <div class="md">${renderMarkdown(res.answer)}</div>
        ${res.sources.length ? `<div class="toolbar small muted">Fuentes: ${res.sources.map((s) => `<span class="chip">${esc(s)}</span>`).join("")}</div>` : ""}
      </article>`;
    form.prompt.value = "";
  } catch (err) {
    out.innerHTML = "";
    toast(err.message, "error");
  } finally {
    button.disabled = false;
  }
}

const li = (main, side = "") => `<li><span>${main}</span>${side ? `<span class="muted">${side}</span>` : ""}</li>`;
const emptyLi = (text) => `<li class="muted">${text}</li>`;

export async function load() {
  const today = (new Date().getDay() + 6) % 7;
  const [ai, tags, sched, events, notes] = await Promise.all([
    api.get("/api/ai").catch(() => null),
    api.get("/api/notes/tags").catch(() => []),
    api.get("/api/schedule").catch(() => []),
    api.get("/api/calendar/upcoming?days=14").catch(() => []),
    api.get("/api/notes").catch(() => []),
  ]);
  if (ai) $("#ai-provider", root).textContent = PROVIDERS[ai.provider] + (ai.model ? ` · ${ai.model}` : "");
  const select = $("#ai-form", root).tag;
  const current = select.value;
  select.innerHTML = `<option value="">Todas las etiquetas</option>` +
    tags.map((t) => `<option value="${esc(t.tag)}">#${esc(t.tag)} (${t.count})</option>`).join("");
  select.value = current;

  const classes = sched.filter((s) => s.day_of_week === today).sort((a, b) => a.start_time.localeCompare(b.start_time));
  $("#q-today", root).innerHTML = classes.length
    ? classes.slice(0, 5).map((c) => li(esc(c.title), `${c.start_time}–${c.end_time}`)).join("")
    : emptyLi(`Sin clases este ${DAYS[today].toLowerCase()}.`);
  $("#q-events", root).innerHTML = events.length
    ? events.slice(0, 5).map((e) => li(`${KINDS[e.kind].icon} ${esc(e.title)}`,
        e.date === isoDate(new Date()) ? "Hoy" : parseDate(e.date).toLocaleDateString("es", { day: "numeric", month: "short" }))).join("")
    : emptyLi("Nada agendado.");
  $("#q-notes", root).innerHTML = notes.length
    ? [...notes].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 5)
        .map((n) => li(esc(n.title), relTime(n.updated_at))).join("")
    : emptyLi("Aún no tienes notas.");
}
