// Tablero de corcho: post-its del horario, apilados por bloque horario.
import { api } from "./api.js";
import { DAYS, closeFicha, el, field, formData, openFicha, pushpin, tilt, toast } from "./ui.js";

const KIND_LABEL = { clase: "Clase", tarea: "Tarea", examen: "Examen", laboratorio: "Lab", otro: "Otro" };
const COLORS = ["amarillo", "rosa", "celeste", "verde", "naranja"];
const PIN_BY_KIND = { clase: "blue", tarea: "green", examen: "red", laboratorio: "yellow", otro: "brass" };
const COLOR_HEX = { amarillo: "#fde27a", rosa: "#ffb7c5", celeste: "#a9d8f2", verde: "#c5e69c", naranja: "#ffc382" };

const board = () => document.getElementById("cork-board");
let slots = new Map(); // "día|hora" -> [notas ordenadas por stack_order]
let busy = false;

function groupNotes(notes) {
  const map = new Map();
  for (const n of notes) {
    const key = `${n.day_of_week}|${n.start_time}`;
    if (!map.has(key)) map.set(key, []);
    map.get(key).push(n);
  }
  for (const list of map.values()) list.sort((a, b) => a.stack_order - b.stack_order || a.id - b.id);
  return map;
}

function renderNote(note, depth) {
  return el(
    "article",
    {
      class: `postit postit--${note.color}`,
      dataset: { id: note.id, depth: Math.min(depth, 3) },
      tabindex: depth === 0 ? "0" : "-1",
      "aria-hidden": depth === 0 ? null : "true",
      "aria-label": `${note.title}, ${note.start_time} a ${note.end_time}`,
    },
    el("span", { class: "postit__pin" }, pushpin(PIN_BY_KIND[note.kind] ?? "red")),
    el("span", { class: `postit__kind postit__kind--${note.kind}` }, KIND_LABEL[note.kind] ?? note.kind),
    el("span", { class: "postit__time" }, `${note.start_time} – ${note.end_time}`),
    el("h3", { class: "postit__title" }, note.title),
    note.location ? el("span", { class: "postit__where" }, `📍 ${note.location}`) : null,
    note.detail ? el("span", { class: "postit__detail" }, note.detail) : null,
  );
}

function syncDepths(stackEl, notes) {
  notes.forEach((note, depth) => {
    const node = stackEl.querySelector(`.postit[data-id="${note.id}"]`);
    if (!node) return;
    node.dataset.depth = Math.min(depth, 3);
    node.tabIndex = depth === 0 ? 0 : -1;
    if (depth === 0) node.removeAttribute("aria-hidden");
    else node.setAttribute("aria-hidden", "true");
  });
  const count = stackEl.querySelector(".stack-ctrl__count");
  if (count) count.textContent = `×${slots.get(stackEl.dataset.slot)?.length ?? notes.length}`;
}

function renderStack(key) {
  const notes = slots.get(key);
  const stack = el("div", { class: "postit-stack", dataset: { slot: key } });
  // Se insertan de abajo hacia arriba para que el DOM respete el apilado.
  notes.forEach((note, depth) => stack.append(renderNote(note, depth)));
  if (notes.length > 1) {
    stack.append(
      el("div", { class: "stack-ctrl" },
        el("span", { class: "stack-ctrl__count", title: "Hojas en este bloque" }, `×${notes.length}`),
        el("button", { class: "stack-ctrl__flip", type: "button", "data-action": "edit", "aria-label": "Editar la hoja de arriba" }, "✎"),
        el("button", { class: "stack-ctrl__flip", type: "button", "data-action": "flip", "aria-label": "Pasar hoja" }, "pasar ↷"),
      ),
    );
  }
  return stack;
}

export function render(notes) {
  slots = groupNotes(notes);
  const today = (new Date().getDay() + 6) % 7;
  const columns = DAYS.map((name, day) => {
    const keys = [...slots.keys()].filter((k) => k.startsWith(`${day}|`)).sort();
    const label = el("div", { class: "day-label", style: { "--tilt": tilt(`d${day}`, 2.5) } },
      el("span", { class: `washi ${["", "washi--mint", "washi--sky", "washi--honey"][day % 4]}` }), name);
    const col = el("div", { class: `day-col${day === today ? " is-today" : ""}`, dataset: { day } }, label);
    if (!keys.length) col.append(el("p", { class: "day-empty" }, "día libre ☕"));
    keys.forEach((key) => col.append(renderStack(key)));
    return col;
  });
  board().replaceChildren(...columns);
}

async function peel(stackEl) {
  const key = stackEl.dataset.slot;
  const notes = slots.get(key);
  if (busy || !notes || notes.length < 2) return;
  busy = true;
  const [top, ...rest] = notes;
  const topEl = stackEl.querySelector(`.postit[data-id="${top.id}"]`);
  const nextEl = stackEl.querySelector(`.postit[data-id="${rest[0].id}"]`);

  topEl.classList.add("is-peeling");
  nextEl.classList.add("is-uncovering");
  const reordered = [...rest, top];
  slots.set(key, reordered);
  // El resto de la pila sube un puesto mientras la hoja se despega.
  syncDepths(stackEl, rest);

  const persist = api.post(`/api/schedule/${top.id}/send-to-back`).catch((err) => {
    toast(`No se pudo guardar el orden: ${err.message}`, "error");
  });

  topEl.addEventListener("animationend", () => {
    topEl.classList.remove("is-peeling");
    nextEl.classList.remove("is-uncovering");
    stackEl.insertBefore(topEl, stackEl.querySelector(".postit")); // al fondo del DOM-pila
    syncDepths(stackEl, reordered);
    topEl.classList.add("is-settling");
    topEl.addEventListener("animationend", () => topEl.classList.remove("is-settling"), { once: true });
    stackEl.querySelector('.postit[data-depth="0"]')?.focus({ preventScroll: true });
    busy = false;
  }, { once: true });
  await persist;
}

function findNote(id) {
  for (const list of slots.values()) {
    const found = list.find((n) => n.id === Number(id));
    if (found) return found;
  }
  return null;
}

function timeInput(name, value) {
  return el("input", { type: "time", name, value, required: true, step: "300" });
}

export function openEditor(note = null, preset = {}) {
  const data = note ?? { title: "", detail: "", kind: "clase", day_of_week: preset.day ?? 0, start_time: "08:00", end_time: "09:40", location: "", color: "amarillo" };
  const daySelect = el("select", { name: "day_of_week" }, DAYS.map((d, i) => el("option", { value: i, selected: i === data.day_of_week }, d)));
  const kindSelect = el("select", { name: "kind" }, Object.entries(KIND_LABEL).map(([v, l]) => el("option", { value: v, selected: v === data.kind }, l)));
  const swatches = el("div", { class: "swatches", role: "radiogroup", "aria-label": "Color del papel" },
    COLORS.flatMap((c) => [
      el("input", { type: "radio", name: "color", id: `sw-${c}`, value: c, checked: c === data.color }),
      el("label", { for: `sw-${c}`, title: c, style: { "background-color": COLOR_HEX[c] } }),
    ]));

  const form = el("form", { class: "form-grid", autocomplete: "off" },
    field("Materia o tarea", el("input", { name: "title", value: data.title, maxlength: "120", required: true }), "span-2"),
    field("Día", daySelect),
    field("Tipo", kindSelect),
    field("Desde", timeInput("start_time", data.start_time)),
    field("Hasta", timeInput("end_time", data.end_time)),
    field("Lugar", el("input", { name: "location", value: data.location, maxlength: "120" }), "span-2"),
    field("Detalle", el("textarea", { name: "detail", maxlength: "2000" }, data.detail), "span-2"),
    el("div", { class: "field span-2" }, "Color del papel", swatches),
    el("div", { class: "form-actions span-2" },
      note ? el("button", { type: "button", class: "btn-paper btn-paper--danger", onclick: () => remove(note) }, "Despegar y tirar") : null,
      el("span", { class: "spacer" }),
      el("button", { type: "button", class: "btn-paper", "data-close": true }, "Cancelar"),
      el("button", { type: "submit", class: "btn-carton tx-carton" }, note ? "Guardar" : "Pegar en el corcho"),
    ),
  );

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const payload = formData(form);
    payload.day_of_week = Number(payload.day_of_week);
    try {
      if (note) await api.patch(`/api/schedule/${note.id}`, payload);
      else await api.post("/api/schedule", payload);
      closeFicha();
      toast(note ? "Post-it actualizado ✎" : "¡Post-it pegado! 📌");
      await load();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  openFicha(note ? "Editar post-it" : "Nuevo post-it", form);
}

async function remove(note) {
  if (!window.confirm(`¿Despegar «${note.title}» del corcho?`)) return;
  try {
    await api.del(`/api/schedule/${note.id}`);
    closeFicha();
    toast("Post-it despegado 🗑️");
    await load();
  } catch (err) {
    toast(err.message, "error");
  }
}

export async function load() {
  try {
    render(await api.get("/api/schedule"));
  } catch (err) {
    toast(`No se pudo leer el horario: ${err.message}`, "error");
  }
}

export function init() {
  document.getElementById("btn-new-postit").addEventListener("click", () => openEditor(null, { day: (new Date().getDay() + 6) % 7 }));
  const cork = board();
  cork.addEventListener("click", (ev) => {
    const stackEl = ev.target.closest(".postit-stack");
    if (!stackEl) return;
    const action = ev.target.closest("[data-action]")?.dataset.action;
    const notes = slots.get(stackEl.dataset.slot) ?? [];
    if (action === "edit") return openEditor(notes[0]);
    if (action === "flip") return peel(stackEl);
    const postit = ev.target.closest('.postit[data-depth="0"]');
    if (!postit) return;
    if (notes.length > 1) peel(stackEl);
    else openEditor(findNote(postit.dataset.id));
  });
  cork.addEventListener("keydown", (ev) => {
    if ((ev.key === "Enter" || ev.key === " ") && ev.target.matches(".postit")) {
      ev.preventDefault();
      ev.target.click();
    }
  });
  return load();
}
