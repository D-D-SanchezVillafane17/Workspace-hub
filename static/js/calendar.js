// Almanaque de pared con pines clavados.
import { api } from "./api.js";
import { MONTHS, closeFicha, el, field, formData, longDate, openFicha, parseISODate, pushpin, tilt, toISODate, toast } from "./ui.js";

export const KINDS = {
  cumple: { label: "Cumpleaños", emoji: "🎂", pin: "red" },
  actividad: { label: "Actividad / Salida", emoji: "⛺", pin: "green" },
  examen: { label: "Examen / Universidad", emoji: "📚", pin: "blue" },
  libre: { label: "Tiempo libre / Proyecto", emoji: "🎸", pin: "yellow" },
};

const state = { year: 0, month: 0, pins: [] };

function pinsOn(iso) {
  return state.pins.filter((p) => p.date === iso);
}

function renderGrid() {
  const { year, month } = state;
  document.getElementById("cal-title").textContent = `${MONTHS[month][0].toUpperCase()}${MONTHS[month].slice(1)} ${year}`;
  const first = new Date(year, month, 1);
  const offset = (first.getDay() + 6) % 7; // lunes primero
  const start = new Date(year, month, 1 - offset);
  const todayIso = toISODate(new Date());
  const cells = [];
  const weeks = Math.ceil((offset + new Date(year, month + 1, 0).getDate()) / 7);
  for (let i = 0; i < weeks * 7; i++) {
    const day = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
    const iso = toISODate(day);
    const pins = pinsOn(iso);
    const out = day.getMonth() !== month;
    const kinds = [...new Set(pins.map((p) => p.kind))].slice(0, 3);
    const label = `${longDate(iso)}${pins.length ? `: ${pins.map((p) => p.title).join(", ")}` : ""}`;
    cells.push(
      el("button", {
        type: "button",
        role: "gridcell",
        class: `cal-day${out ? " is-out" : ""}${iso === todayIso ? " is-today" : ""}`,
        dataset: { date: iso },
        "aria-label": label,
      },
        el("span", { class: "cal-day__num" }, day.getDate()),
        pins.length ? el("span", { class: "cal-day__pins" },
          kinds.map((k) => el("span", { class: "cal-pin", style: { transform: `rotate(${tilt(iso + k, 12)})` } },
            pushpin(KINDS[k].pin), el("span", { class: "cal-pin__emoji" }, KINDS[k].emoji)))) : null,
        pins.length && !out ? el("span", { class: "cal-day__titles" }, pins.map((p) => p.title).join(" · ")) : null,
      ),
    );
  }
  document.getElementById("cal-grid").replaceChildren(...cells);
}

function renderLegend() {
  document.getElementById("cal-legend").replaceChildren(
    ...Object.values(KINDS).map((k) => el("li", {}, pushpin(k.pin), `${k.emoji} ${k.label}`)),
  );
}

async function renderUpcoming() {
  try {
    const pins = (await api.get("/api/calendar/upcoming?days=60")).slice(0, 7);
    const list = document.getElementById("upcoming-list");
    if (!pins.length) {
      list.replaceChildren(el("li", { class: "upcoming__what" }, "Nada a la vista. ¡Buen momento para planear algo!"));
      return;
    }
    list.replaceChildren(...pins.map((p) => {
      const d = parseISODate(p.date);
      return el("li", { class: "upcoming__item", style: { "--tilt": tilt(p.title, 1.2) } },
        el("span", { class: "upcoming__date" }, d.getDate(), el("small", {}, MONTHS[d.getMonth()].slice(0, 3))),
        el("span", { class: "upcoming__what" }, `${p.emoji} ${p.title}`, el("small", {}, [p.time, p.location].filter(Boolean).join(" · ") || KINDS[p.kind].label)),
      );
    }));
  } catch (err) {
    toast(err.message, "error");
  }
}

export async function load() {
  try {
    state.pins = await api.get(`/api/calendar?year=${state.year}&month=${state.month + 1}`);
    renderGrid();
  } catch (err) {
    toast(`No se pudo leer el almanaque: ${err.message}`, "error");
  }
  renderUpcoming();
}

function eventForm(iso, event = null) {
  const data = event ?? { title: "", date: iso, kind: "actividad", time: "", location: "", description: "" };
  const form = el("form", { class: "form-grid", autocomplete: "off" },
    field("¿Qué pasa?", el("input", { name: "title", value: data.title, maxlength: "120", required: true }), "span-2"),
    field("Fecha", el("input", { type: "date", name: "date", value: data.date, required: true })),
    field("Hora", el("input", { type: "time", name: "time", value: data.time })),
    field("Pin", el("select", { name: "kind" }, Object.entries(KINDS).map(([v, k]) => el("option", { value: v, selected: v === data.kind }, `${k.emoji} ${k.label}`)))),
    field("Lugar", el("input", { name: "location", value: data.location, maxlength: "120" })),
    field("Detalles", el("textarea", { name: "description", maxlength: "4000" }, data.description), "span-2"),
    el("div", { class: "form-actions span-2" },
      el("span", { class: "spacer" }),
      el("button", { type: "button", class: "btn-paper", "data-close": true }, "Cancelar"),
      el("button", { type: "submit", class: "btn-carton tx-carton" }, event ? "Guardar" : "Clavar pin 📌"),
    ),
  );
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      if (event) await api.patch(`/api/events/${event.id}`, formData(form));
      else await api.post("/api/events", formData(form));
      closeFicha();
      toast(event ? "Pin actualizado" : "¡Pin clavado en el almanaque!");
      await load();
    } catch (err) {
      toast(err.message, "error");
    }
  });
  return form;
}

export function openNewEvent(iso = toISODate(new Date())) {
  openFicha("Clavar un pin nuevo", eventForm(iso));
}

function openDay(iso) {
  const pins = pinsOn(iso);
  const items = pins.map((p) => {
    const actions = el("div", { class: "pin-card__actions" });
    if (p.source === "event") {
      actions.append(
        el("button", { type: "button", class: "btn-paper", onclick: async () => {
          const event = await api.get(`/api/events/${p.ref_id}`);
          openFicha("Editar pin", eventForm(iso, event));
        } }, "Editar"),
        el("button", { type: "button", class: "btn-paper btn-paper--danger", onclick: async () => {
          if (!window.confirm(`¿Desclavar «${p.title}»?`)) return;
          try {
            await api.del(`/api/events/${p.ref_id}`);
            toast("Pin desclavado");
            closeFicha();
            await load();
          } catch (err) { toast(err.message, "error"); }
        } }, "Desclavar"),
      );
    } else {
      actions.append(el("a", { class: "btn-paper", href: "#bitacora", "data-close": true }, "Ver su Polaroid →"));
    }
    return el("div", { class: "pin-card__item" },
      pushpin(KINDS[p.kind].pin),
      el("h4", {}, `${p.emoji} ${p.title}`),
      el("div", { class: "pin-card__meta" }, [p.time && `🕰 ${p.time}`, p.location && `📍 ${p.location}`, KINDS[p.kind].label].filter(Boolean).join(" · ")),
      p.description ? el("p", { class: "pin-card__desc" }, p.description) : null,
      actions,
    );
  });
  const body = el("div", {},
    el("div", { class: "pin-card" }, items.length ? items : el("p", {}, "Ningún pin este día. ¿Clavamos uno?")),
    el("div", { class: "form-actions" },
      el("button", { type: "button", class: "btn-carton tx-carton", onclick: () => openFicha("Clavar un pin nuevo", eventForm(iso)) }, "＋ Clavar pin aquí")),
  );
  const title = longDate(iso);
  openFicha(title[0].toUpperCase() + title.slice(1), body);
}

export function init() {
  const now = new Date();
  state.year = now.getFullYear();
  state.month = now.getMonth();
  renderLegend();
  const move = (delta) => {
    const d = new Date(state.year, state.month + delta, 1);
    state.year = d.getFullYear();
    state.month = d.getMonth();
    load();
  };
  document.getElementById("cal-prev").addEventListener("click", () => move(-1));
  document.getElementById("cal-next").addEventListener("click", () => move(1));
  document.getElementById("btn-new-event").addEventListener("click", () => openNewEvent());
  document.getElementById("cal-grid").addEventListener("click", (ev) => {
    const cell = ev.target.closest(".cal-day");
    if (cell) openDay(cell.dataset.date);
  });
  return load();
}
