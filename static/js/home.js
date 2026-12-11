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
      <section class="card brief" aria-labelledby="brief-title">
        <header class="brief__head"><h2 id="brief-title">☀ Resumen de Hoy</h2><span class="muted small" id="brief-date"></span></header>
        <div class="brief__grid">
          <a class="brief__col" href="#horario"><span class="eyebrow">Clases de hoy</span><ul class="quick__list" id="brief-classes"></ul></a>
          <a class="brief__col" href="#calendario"><span class="eyebrow">Eventos de hoy</span><ul class="quick__list" id="brief-pins"></ul></a>
          <a class="brief__col" href="#personas"><span class="eyebrow">Cumpleaños · 7 días</span><ul class="quick__list" id="brief-bdays"></ul></a>
          <a class="brief__col" href="#correo"><span class="eyebrow">Correo sin leer</span><ul class="quick__list" id="brief-mail"></ul></a>
        </div>
      </section>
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

const inDays = (d) => d === 0 ? "¡Hoy!" : d === 1 ? "Mañana" : `En ${d} días`;

function renderMail(mail) {
  const box = $("#brief-mail", root);
  if (!mail) { box.innerHTML = emptyLi("Consultando buzón…"); return; }
  if (!mail.connected) { box.innerHTML = emptyLi("Conecta tu buzón en Correo."); return; }
  if (!mail.ok) { box.innerHTML = emptyLi("El buzón no respondió."); return; }
  box.innerHTML = li("🎓 Universidad", `<b>${mail.university_unread}</b>`) + li("⚑ Importantes", `<b>${mail.important_unread}</b>`)
    + li("✉ Total sin leer", `<b>${mail.unread}</b>`);
}

async function loadBriefing() {
  const day = isoDate(new Date());
  let b;
  try { b = await api.get(`/api/briefing?day=${day}&mail=false`); } catch { return; }
  $("#brief-date", root).textContent = parseDate(b.date).toLocaleDateString("es", { weekday: "long", day: "numeric", month: "long" });
  $("#brief-classes", root).innerHTML = b.classes.length
    ? b.classes.map((c) => li(esc(c.title) + (c.location ? ` <small class="muted">· ${esc(c.location)}</small>` : ""), `${c.start_time}–${c.end_time}`)).join("")
    : emptyLi("Sin clases hoy.");
  $("#brief-pins", root).innerHTML = b.today_pins.length
    ? b.today_pins.map((p) => li(`${KINDS[p.kind].icon} ${esc(p.title)}`, p.time || "")).join("")
    : emptyLi("Nada agendado hoy.");
  $("#brief-bdays", root).innerHTML = b.birthdays.length
    ? b.birthdays.map((p) => li(`🎂 ${esc(p.title.replace(/^Cumpleaños de /, ""))}`,
        `<span class="badge${p.days_until <= 3 ? " badge--warn" : ""}">${inDays(p.days_until)}</span>`)).join("")
    : emptyLi("Ninguno esta semana.");
  renderMail(null);
  const full = await api.get(`/api/briefing?day=${day}`).catch(() => null);
  renderMail(full ? full.mail : { connected: true, ok: false });
}

export async function load() {
  loadBriefing();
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
