import { api } from "./api.js";
import { $, $$, confirmModal, esc, openModal, pad, toast } from "./ui.js";

const DAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];
const KINDS = { clase: "Clase", laboratorio: "Laboratorio", tarea: "Tarea", examen: "Examen", otro: "Otro" };
const COLORS = ["celeste", "verde", "amarillo", "naranja", "rosa"];
const FIRST = 7;
const LAST = 23;
const HH = 56;

let root;
let items = [];

const mins = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
const hhmm = (m) => `${pad(Math.floor(m / 60))}:${pad(m % 60)}`;

export function init() {
  root = $("#view-horario");
  root.innerHTML = `
    <div class="page">
      <div class="page__head">
        <div><h1>Horario universitario</h1><p class="muted">Haz clic en una franja para añadir un curso; usa 📊 en cada curso para registrar tus notas. Las tareas que comparten hora se apilan: pasa el cursor para desplegarlas.</p></div>
        <span class="spacer"></span>
        <a class="btn" href="#calendario">▦ Calendario</a>
        <button class="btn btn--primary" id="sched-add">＋ Añadir bloque</button>
      </div>
      <div class="legend" id="sched-legend"></div>
      <div class="sched" id="sched-grid" style="--hh:${HH}px"></div>
    </div>`;
  $("#sched-add", root).addEventListener("click", () => edit({ day_of_week: 0, start_time: "08:00", end_time: "10:00" }));
}

export async function load() {
  try {
    items = await api.get("/api/schedule");
  } catch (err) {
    return toast(err.message, "error");
  }
  render();
}

function layout(day) {
  const groups = new Map();
  for (const it of items.filter((i) => i.day_of_week === day)) {
    if (!groups.has(it.start_time)) groups.set(it.start_time, []);
    groups.get(it.start_time).push(it);
  }
  const stacks = [...groups.values()].map((list) => {
    list.sort((a, b) => a.stack_order - b.stack_order || a.id - b.id);
    return { list, start: mins(list[0].start_time), end: Math.max(...list.map((i) => mins(i.end_time))) };
  }).sort((a, b) => a.start - b.start);
  const clusters = [];
  for (const s of stacks) {
    const c = clusters.at(-1);
    if (c && s.start < c.end) { c.items.push(s); c.end = Math.max(c.end, s.end); } else clusters.push({ items: [s], end: s.end });
  }
  for (const c of clusters) {
    const lanes = [];
    for (const s of c.items) {
      let lane = lanes.findIndex((end) => end <= s.start);
      if (lane < 0) lane = lanes.push(0) - 1;
      lanes[lane] = s.end;
      s.lane = lane;
    }
    c.items.forEach((s) => { s.lanes = lanes.length; });
  }
  return stacks;
}

function render() {
  const grid = $("#sched-grid", root);
  const today = (new Date().getDay() + 6) % 7;
  const hours = Array.from({ length: LAST - FIRST }, (_, i) => FIRST + i);
  let html = `<div class="sched__corner"></div>${DAYS.map((d, i) => `<div class="sched__day${i === today ? " today" : ""}">${d}</div>`).join("")}`;
  html += `<div class="sched__hours">${hours.map((h) => `<div class="sched__hour">${h === FIRST ? "" : `${pad(h)}:00`}</div>`).join("")}</div>`;
  DAYS.forEach((_, day) => {
    html += `<div class="sched__col" style="height:${hours.length * HH}px">`;
    html += hours.map((h, i) => `<div class="slot-hit" style="top:${i * HH}px" data-day="${day}" data-hour="${h}" title="Añadir a las ${pad(h)}:00"></div>`).join("");
    for (const s of layout(day)) {
      const top = ((s.start - FIRST * 60) / 60) * HH;
      const height = Math.max(((s.end - s.start) / 60) * HH - 3, 26);
      const width = 100 / s.lanes;
      html += `<div class="stack" style="top:${top}px;height:${height}px;left:calc(${s.lane * width}% + 3px);width:calc(${width}% - ${s.list.length > 1 ? 18 : 6}px)">
        ${s.list.map((it, i) => `
          <article class="block" style="--c:var(--c-${it.color});--i:${i}" data-id="${it.id}" tabindex="0">
            <b>${esc(it.title)}</b>
            <small class="mono">${it.start_time}–${it.end_time} · ${KINDS[it.kind]}</small>
            ${it.location ? `<small>📍 ${esc(it.location)}</small>` : ""}
            ${it.detail ? `<small>👤 ${esc(it.detail)}</small>` : ""}
            <button class="block__grades" data-grades="${it.id}" title="Calificaciones y promedio" aria-label="Calificaciones de ${esc(it.title)}">📊</button>
            ${i === 0 && s.list.length > 1 ? `<span class="block__count">${s.list.length}</span><button class="block__cycle" data-cycle="${it.id}" title="Pasar al fondo de la pila">⟳</button>` : ""}
          </article>`).join("")}
      </div>`;
    }
    html += `</div>`;
  });
  grid.innerHTML = html;
  $("#sched-legend", root).innerHTML = Object.entries(KINDS).map(([k, l]) =>
    `<span>${l}: <b>${items.filter((i) => i.kind === k).length}</b></span>`).join("") + `<span>Total: <b>${items.length}</b> bloques</span>`;

  $$(".slot-hit", grid).forEach((c) => c.addEventListener("click", () => {
    const h = Number(c.dataset.hour);
    edit({ day_of_week: Number(c.dataset.day), start_time: hhmm(h * 60), end_time: hhmm(Math.min(h + 2, 23) * 60 + (h + 2 > 23 ? 59 : 0)) });
  }));
  $$(".block", grid).forEach((b) => {
    const open = () => edit(items.find((i) => i.id === Number(b.dataset.id)));
    b.addEventListener("click", (ev) => { if (!ev.target.closest("[data-cycle],[data-grades]")) open(); });
    b.addEventListener("keydown", (ev) => { if (ev.key === "Enter") open(); });
  });
  $$("[data-cycle]", grid).forEach((btn) => btn.addEventListener("click", () => cycle(btn)));
  $$("[data-grades]", grid).forEach((btn) => btn.addEventListener("click", (ev) => {
    ev.stopPropagation();
    grades(items.find((i) => i.id === Number(btn.dataset.grades)).title);
  }));
}

async function cycle(btn) {
  const card = btn.closest(".block");
  card.classList.add("is-flipping");
  try {
    const stack = await api.post(`/api/schedule/${btn.dataset.cycle}/send-to-back`);
    for (const updated of stack) Object.assign(items.find((i) => i.id === updated.id), updated);
    setTimeout(render, 300);
  } catch (err) {
    card.classList.remove("is-flipping");
    toast(err.message, "error");
  }
}

function edit(it) {
  const isNew = !it.id;
  openModal({
    title: isNew ? "Nuevo bloque" : "Editar bloque",
    body: `
      <label class="field">Curso o tarea<input name="title" required maxlength="120" value="${esc(it.title || "")}" placeholder="Cálculo II"></label>
      <div class="form__row">
        <label class="field">Tipo<select name="kind">${Object.entries(KINDS).map(([k, l]) => `<option value="${k}"${(it.kind || "clase") === k ? " selected" : ""}>${l}</option>`).join("")}</select></label>
        <label class="field">Día<select name="day">${DAYS.map((d, i) => `<option value="${i}"${it.day_of_week === i ? " selected" : ""}>${d}</option>`).join("")}</select></label>
      </div>
      <div class="form__row">
        <label class="field">Inicio<input name="start" type="time" required value="${it.start_time}"></label>
        <label class="field">Fin<input name="end" type="time" required value="${it.end_time}"></label>
      </div>
      <div class="form__row">
        <label class="field">Aula<input name="location" maxlength="120" value="${esc(it.location || "")}" placeholder="A-204"></label>
        <label class="field">Docente<input name="detail" maxlength="2000" value="${esc(it.detail || "")}" placeholder="Mg. Pérez"></label>
      </div>
      <div class="field">Color
        <div class="swatches">${COLORS.map((c) => `<label style="--c:var(--c-${c})" title="${c}"><input type="radio" name="color" value="${c}"${(it.color || "celeste") === c ? " checked" : ""}><span></span></label>`).join("")}</div>
      </div>`,
    actions: isNew ? [] : [
      { label: "Eliminar", className: "btn--danger", onClick: () => remove(it) },
      { label: "📊 Calificaciones", onClick: () => { setTimeout(() => grades(it.title)); } },
    ],
    onSubmit: async (form) => {
      const data = {
        title: form.title.value.trim(), kind: form.kind.value, day_of_week: Number(form.day.value),
        start_time: form.start.value, end_time: form.end.value, location: form.location.value.trim(),
        detail: form.detail.value.trim(), color: form.color.value,
      };
      if (isNew) items.push(await api.post("/api/schedule", data));
      else Object.assign(it, await api.patch(`/api/schedule/${it.id}`, data));
      await load();
    },
  });
}

function remove(it) {
  setTimeout(async () => {
    if (!(await confirmModal(`Se eliminará «${it.title}» del horario.`))) return;
    await api.del(`/api/schedule/${it.id}`).catch((err) => toast(err.message, "error"));
    load();
  });
}

// ---------- Calificaciones (fórmula Continental, escala 0–20) ----------
const PASS = 10.5;
const r2 = (x) => (Math.round((x + 1e-9) * 100) / 100).toFixed(2);

/** Mismo cálculo que app/services/grades.py, en vivo mientras se escribe. */
function gradeSummary(items) {
  const fin = items.find((i) => i.code === "EF") || items.at(-1);
  const scored = items.filter((i) => i.score !== null);
  const acc = scored.reduce((n, i) => n + (i.score * i.weight) / 100, 0);
  const graded = scored.reduce((n, i) => n + i.weight, 0);
  const avg = graded ? (acc * 100) / graded : null;
  const label = `${fin.code} (${fin.weight}%)`;
  if (fin.score !== null) {
    if (graded >= 99.99) return { acc, avg, state: acc >= PASS ? "ok" : "bad", msg: `Promedio final ${r2(acc)}: ${acc >= PASS ? "aprobaste" : "desaprobaste"} el curso.` };
    return acc >= PASS ? { acc, avg, state: "ok", msg: `Ya aprobaste: llevas ${r2(acc)} puntos.` }
      : { acc, avg, state: "", msg: `Llevas ${r2(acc)} puntos; faltan rubros por registrar.` };
  }
  const need = Math.max(0, ((PASS - acc) * 100) / fin.weight);
  if (acc >= PASS) return { acc, avg, state: "ok", msg: `Ya aprobaste: llevas ${r2(acc)} puntos sin el ${fin.code}.` };
  const base = `Nota mínima necesaria en ${label} para aprobar (${PASS}): ${r2(need)}`;
  return need > 20 ? { acc, avg, state: "bad", msg: `${base} — no alcanza con el ${fin.code}.` } : { acc, avg, state: "", msg: base };
}

function readGrades(form) {
  return $$("tbody tr", form).map((tr) => {
    const [code, label, weight, score] = $$("input", tr).map((i) => i.value.trim());
    return { code: code.toUpperCase(), label, weight: Number(weight) || 0, score: score === "" ? null : Number(score) };
  });
}

async function grades(course) {
  let book;
  try { book = await api.get(`/api/grades?course=${encodeURIComponent(course)}`); } catch (err) { return toast(err.message, "error"); }
  const row = (i) => `<tr>
    <td><input maxlength="12" required value="${esc(i.code)}" aria-label="Código"></td>
    <td><input maxlength="60" required value="${esc(i.label)}" aria-label="Rubro"></td>
    <td><input type="number" min="1" max="100" step="0.5" required value="${i.weight}" aria-label="Peso %"></td>
    <td><input type="number" min="0" max="20" step="0.01" value="${i.score ?? ""}" placeholder="—" aria-label="Nota"></td></tr>`;
  const form = openModal({
    title: `📊 Calificaciones · ${course}`,
    wide: true,
    submit: "Guardar notas",
    body: `
      <p class="muted small">Escala vigesimal (0–20). Deja vacía la nota de un rubro pendiente. Los pesos deben sumar 100%.</p>
      <table class="grades"><thead><tr><th>Código</th><th>Rubro</th><th>Peso %</th><th>Nota</th></tr></thead>
        <tbody>${book.items.map(row).join("")}</tbody></table>
      <div class="grades__sum" id="grades-sum" aria-live="polite"></div>`,
    actions: book.saved ? [{ label: "Restablecer", className: "btn--danger", onClick: () => api.del(`/api/grades?course=${encodeURIComponent(course)}`).then(() => toast("Calificaciones restablecidas")) }] : [],
    onSubmit: async (f) => {
      const res = await api.put("/api/grades", { course, items: readGrades(f) });
      toast(res.summary.message);
    },
  });
  const update = () => {
    const items = readGrades(form);
    const total = items.reduce((n, i) => n + i.weight, 0);
    const box = $("#grades-sum", form);
    if (!box) return;
    if (Math.abs(total - 100) > 0.01) {
      box.className = "grades__sum is-bad";
      box.innerHTML = `Los pesos suman <b>${total}%</b>; ajústalos hasta 100%.`;
      return;
    }
    const s = gradeSummary(items);
    box.className = `grades__sum${s.state ? ` is-${s.state}` : ""}`;
    box.innerHTML = `<span>Promedio ponderado actual: <b class="big">${r2(s.acc)}</b> / 20
      ${s.avg !== null ? `<small class="muted">· promedio de lo evaluado ${r2(s.avg)}</small>` : ""}</span><b>${esc(s.msg)}</b>`;
  };
  form.addEventListener("input", update);
  $("#modal").addEventListener("close", () => form.removeEventListener("input", update), { once: true });
  update();
}
