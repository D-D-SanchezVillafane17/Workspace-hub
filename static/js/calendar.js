import { api } from "./api.js";
import { $, $$, confirmModal, emit, esc, isoDate, openModal, parseDate, toast } from "./ui.js";

export const KINDS = {
  cumple: { label: "Cumpleaños", icon: "🎂", color: "var(--k-cumple)" },
  examen: { label: "Universidad", icon: "🎓", color: "var(--k-examen)" },
  actividad: { label: "Actividades", icon: "🎯", color: "var(--k-actividad)" },
  libre: { label: "Libre", icon: "🌿", color: "var(--k-libre)" },
};
const DOW = ["LUN", "MAR", "MIÉ", "JUE", "VIE", "SÁB", "DOM"];
const MONTH = (d) => d.toLocaleDateString("es", { month: "long", year: "numeric" });

let root;
let cursor = new Date();
let mini = new Date();
let view = localStorage.getItem("cal-view") || "month";
let hidden = new Set(JSON.parse(localStorage.getItem("cal-hidden") || "[]"));
const cache = new Map();

const startOfWeek = (d) => { const x = new Date(d.getFullYear(), d.getMonth(), d.getDate()); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x; };
const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };

export function init() {
  root = $("#view-calendario");
  root.innerHTML = `
    <div class="cal">
      <aside class="cal__side">
        <button class="btn cal__create" id="cal-create">＋ Crear</button>
        <div class="mini" id="cal-mini"></div>
        <div class="cal-alerts" id="cal-alerts"></div>
        <div class="filters">
          <span class="eyebrow">Mis categorías</span>
          ${Object.entries(KINDS).map(([k, v]) => `
            <label style="--k:${v.color}"><input type="checkbox" data-kind="${k}"${hidden.has(k) ? "" : " checked"}>
              <span>${v.icon} ${v.label}</span></label>`).join("")}
        </div>
      </aside>
      <div class="cal__main">
        <div class="cal__bar">
          <button class="btn" id="cal-today">Hoy</button>
          <button class="icon-btn" id="cal-prev" aria-label="Anterior">‹</button>
          <button class="icon-btn" id="cal-next" aria-label="Siguiente">›</button>
          <h2 id="cal-title"></h2>
          <span class="spacer"></span>
          <div class="segmented">
            <button data-cview="month">Mes</button><button data-cview="week">Semana</button><a href="#horario">Horario</a>
          </div>
        </div>
        <div id="cal-grid" style="flex:1;display:flex;min-height:0"></div>
      </div>
    </div>`;
  $("#cal-create", root).addEventListener("click", () => editEvent({ date: isoDate(cursor) }));
  $("#cal-today", root).addEventListener("click", () => { cursor = new Date(); mini = new Date(); render(); });
  $("#cal-prev", root).addEventListener("click", () => step(-1));
  $("#cal-next", root).addEventListener("click", () => step(1));
  $$("[data-cview]", root).forEach((b) => b.addEventListener("click", () => {
    view = b.dataset.cview;
    localStorage.setItem("cal-view", view);
    render();
  }));
  $$("[data-kind]", root).forEach((c) => c.addEventListener("change", () => {
    c.checked ? hidden.delete(c.dataset.kind) : hidden.add(c.dataset.kind);
    localStorage.setItem("cal-hidden", JSON.stringify([...hidden]));
    render();
  }));
  document.addEventListener("hub:calendar-changed", () => { cache.clear(); if (root.classList.contains("is-active")) renderAlerts(); });
}

export function load() { cache.clear(); render(); renderAlerts(); }

async function renderAlerts() {
  const pins = await api.get("/api/calendar/upcoming?days=3").catch(() => []);
  const near = pins.filter(soon);
  $("#cal-alerts", root).innerHTML = near.map((p) => `<div class="cal-alert" role="status">🎂 <span><b>${esc(p.title.replace(/^Cumpleaños de /, ""))}</b><br>
    <small>${p.days_until === 0 ? "¡Es hoy!" : p.days_until === 1 ? "Mañana" : `Faltan ${p.days_until} días`}</small></span></div>`).join("");
}

function step(dir) {
  if (view === "month") cursor = new Date(cursor.getFullYear(), cursor.getMonth() + dir, 1);
  else cursor = addDays(cursor, 7 * dir);
  mini = new Date(cursor);
  render();
}

async function pinsBetween(from, to) {
  const months = [];
  for (let d = new Date(from.getFullYear(), from.getMonth(), 1); d <= to; d.setMonth(d.getMonth() + 1)) {
    months.push([d.getFullYear(), d.getMonth() + 1]);
  }
  const lists = await Promise.all(months.map(async ([y, m]) => {
    const key = `${y}-${m}`;
    if (!cache.has(key)) cache.set(key, api.get(`/api/calendar?year=${y}&month=${m}`).catch((err) => { cache.delete(key); toast(err.message, "error"); return []; }));
    return cache.get(key);
  }));
  const byDay = new Map();
  for (const pin of lists.flat()) {
    if (hidden.has(pin.kind)) continue;
    if (!byDay.has(pin.date)) byDay.set(pin.date, []);
    byDay.get(pin.date).push(pin);
  }
  for (const list of byDay.values()) list.sort((a, b) => (a.time || "").localeCompare(b.time || ""));
  return byDay;
}

const soon = (pin) => pin.kind === "cumple" && pin.days_until !== null && pin.days_until >= 0 && pin.days_until <= 3;
const chip = (pin, i) => `<button class="ev${soon(pin) ? " ev--soon" : ""}" style="--k:${KINDS[pin.kind].color}" data-pin="${i}" title="${esc(pin.title)}">
  ${KINDS[pin.kind].icon}${pin.time ? ` <span class="ev__time">${pin.time}</span>` : ""} ${esc(pin.title)}${soon(pin) ? ` <span class="badge badge--warn">${pin.days_until === 0 ? "¡Hoy!" : `${pin.days_until}d`}</span>` : ""}</button>`;

async function render() {
  $$("[data-cview]", root).forEach((b) => b.classList.toggle("is-active", b.dataset.cview === view));
  renderMini();
  const grid = $("#cal-grid", root);
  const today = isoDate(new Date());
  const flat = [];
  const pinHtml = (pin) => chip(pin, flat.push(pin) - 1);

  if (view === "month") {
    $("#cal-title", root).textContent = MONTH(cursor);
    const start = startOfWeek(new Date(cursor.getFullYear(), cursor.getMonth(), 1));
    const end = addDays(start, 41);
    const byDay = await pinsBetween(start, end);
    let html = DOW.map((d) => `<div class="month__dow">${d}</div>`).join("");
    for (let i = 0; i < 42; i++) {
      const d = addDays(start, i);
      const key = isoDate(d);
      const pins = byDay.get(key) || [];
      html += `<div class="month__cell${d.getMonth() !== cursor.getMonth() ? " out" : ""}${key === today ? " today" : ""}" data-date="${key}">
        <span class="month__num">${d.getDate()}</span>
        ${pins.slice(0, 3).map(pinHtml).join("")}
        ${pins.length > 3 ? `<span class="more">+${pins.length - 3} más</span>` : ""}</div>`;
    }
    grid.innerHTML = `<div class="month" style="grid-template-rows:auto repeat(6,1fr)">${html}</div>`;
  } else {
    const start = startOfWeek(cursor);
    const end = addDays(start, 6);
    $("#cal-title", root).textContent = `${start.getDate()} – ${end.toLocaleDateString("es", { day: "numeric", month: "short", year: "numeric" })}`;
    const byDay = await pinsBetween(start, end);
    grid.innerHTML = `<div class="week">${DOW.map((dow, i) => {
      const d = addDays(start, i);
      const key = isoDate(d);
      const pins = byDay.get(key) || [];
      return `<div class="week__col${key === today ? " today" : ""}" data-date="${key}">
        <div class="week__head"><span class="eyebrow">${dow}</span><b>${d.getDate()}</b></div>
        ${pins.map((p) => pinHtml(p).replace("</button>", `${p.location ? `<br><small class="muted">${esc(p.location)}</small>` : ""}</button>`)).join("")}
      </div>`;
    }).join("")}</div>`;
  }
  $$("[data-pin]", grid).forEach((b) => b.addEventListener("click", (ev) => { ev.stopPropagation(); showPin(flat[b.dataset.pin]); }));
  $$("[data-date]", grid).forEach((c) => c.addEventListener("click", () => editEvent({ date: c.dataset.date })));
}

function renderMini() {
  const box = $("#cal-mini", root);
  const start = startOfWeek(new Date(mini.getFullYear(), mini.getMonth(), 1));
  const today = isoDate(new Date());
  const sel = isoDate(cursor);
  let cells = "LMXJVSD".split("").map((d) => `<span>${d}</span>`).join("");
  for (let i = 0; i < 42; i++) {
    const d = addDays(start, i);
    const key = isoDate(d);
    const cls = [d.getMonth() !== mini.getMonth() && "out", key === today && "today", key === sel && "sel"].filter(Boolean).join(" ");
    cells += `<button class="${cls}" data-mini="${key}">${d.getDate()}</button>`;
  }
  box.innerHTML = `<div class="mini__head"><span style="flex:1;text-transform:capitalize">${MONTH(mini)}</span>
    <button class="icon-btn" data-mstep="-1" aria-label="Mes anterior">‹</button><button class="icon-btn" data-mstep="1" aria-label="Mes siguiente">›</button></div>
    <div class="mini__grid">${cells}</div>`;
  $$("[data-mstep]", box).forEach((b) => b.addEventListener("click", () => {
    mini = new Date(mini.getFullYear(), mini.getMonth() + Number(b.dataset.mstep), 1);
    renderMini();
  }));
  $$("[data-mini]", box).forEach((b) => b.addEventListener("click", () => { cursor = parseDate(b.dataset.mini); mini = new Date(cursor); render(); }));
}

function showPin(pin) {
  const k = KINDS[pin.kind];
  const date = parseDate(pin.date).toLocaleDateString("es", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const actions = pin.source === "event"
    ? [
        { label: "Eliminar", className: "btn--danger", onClick: () => removeEvent(pin.ref_id, pin.title) },
        { label: "Editar", onClick: async () => { const ev = await api.get(`/api/events/${pin.ref_id}`); setTimeout(() => editEvent(ev)); } },
      ]
    : [{ label: "Ver ficha", onClick: () => { location.hash = "personas"; } }];
  openModal({
    title: k.label,
    body: `<div class="pop__hero" style="--k:${k.color}">${k.icon}</div>
      <h3>${esc(pin.title)}</h3>
      <div class="kv"><span>📅</span><span style="text-transform:capitalize">${date}${pin.time ? ` · ${pin.time}` : ""}</span>
      ${pin.location ? `<span>📍</span><span>${esc(pin.location)}</span>` : ""}
      ${pin.description ? `<span>≡</span><span style="white-space:pre-wrap">${esc(pin.description)}</span>` : ""}</div>`,
    actions,
  });
}

function editEvent(ev) {
  const isNew = !ev.id;
  openModal({
    title: isNew ? "Nuevo evento" : "Editar evento",
    body: `
      <label class="field">Título<input name="title" required maxlength="120" value="${esc(ev.title || "")}"></label>
      <div class="form__row">
        <label class="field">Fecha<input name="date" type="date" required value="${esc(ev.date || "")}"></label>
        <label class="field">Hora<input name="time" type="time" value="${esc(ev.time || "")}"></label>
      </div>
      <div class="field">Categoría
        <div class="toolbar">${Object.entries(KINDS).map(([key, v]) => `
          <label class="pill" style="--k:${v.color}"><input type="radio" name="kind" value="${key}"${(ev.kind || "actividad") === key ? " checked" : ""}> ${v.icon} ${v.label}</label>`).join("")}</div>
      </div>
      <label class="field">Lugar<input name="location" maxlength="120" value="${esc(ev.location || "")}"></label>
      <label class="field">Descripción<textarea name="description" rows="3" maxlength="4000">${esc(ev.description || "")}</textarea></label>`,
    onSubmit: async (form) => {
      const data = {
        title: form.title.value.trim(), date: form.date.value, time: form.time.value,
        kind: form.kind.value, location: form.location.value.trim(), description: form.description.value.trim(),
      };
      if (isNew) await api.post("/api/events", data);
      else await api.patch(`/api/events/${ev.id}`, data);
      toast(isNew ? "Evento creado" : "Evento actualizado");
      changed();
    },
  });
}

async function removeEvent(id, title) {
  setTimeout(async () => {
    if (!(await confirmModal(`Se eliminará «${title}».`))) return;
    await api.del(`/api/events/${id}`).catch((err) => toast(err.message, "error"));
    changed();
  });
}

function changed() {
  cache.clear();
  emit("hub:calendar-changed");
  render();
}
