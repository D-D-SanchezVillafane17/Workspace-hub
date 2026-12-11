import { api } from "./api.js";
import { $, $$, confirmModal, emit, esc, hue, openModal, parseDate, toast } from "./ui.js";

let root;
let people = [];

export function init() {
  root = $("#view-personas");
  root.innerHTML = `
    <div class="page">
      <div class="page__head"><div><h1>Personas</h1><p class="muted">Tu directorio de amigos, gustos y cumpleaños.</p></div>
        <span class="spacer"></span><input type="search" id="people-q" placeholder="Buscar…" style="width:220px" aria-label="Buscar personas">
        <button class="btn btn--primary" id="people-add">＋ Nueva persona</button></div>
      <div class="bday-strip" id="bdays"></div>
      <div class="people" id="people-grid"></div>
    </div>`;
  $("#people-add", root).addEventListener("click", () => edit({}));
  $("#people-q", root).addEventListener("input", render);
}

export async function load() {
  try { people = await api.get("/api/people"); } catch (err) { return toast(err.message, "error"); }
  render();
}

const fmt = (iso, opts) => parseDate(iso).toLocaleDateString("es", opts);
const when = (d) => d === 0 ? "¡Hoy!" : d === 1 ? "Mañana" : `En ${d} días`;
const split = (s) => s.split(/[,\n]/).map((x) => x.trim()).filter(Boolean);

function render() {
  const q = $("#people-q", root).value.trim().toLowerCase();
  const soon = people.filter((p) => p.days_until_birthday !== null && p.days_until_birthday <= 30)
    .sort((a, b) => a.days_until_birthday - b.days_until_birthday);
  $("#bdays", root).innerHTML = soon.map((p) => `
    <div class="card bday"><b>🎂</b><div><strong>${esc(p.name)}</strong>${p.days_until_birthday <= 3 ? ` <span class="badge badge--warn">⚠ ${when(p.days_until_birthday)}</span>` : ""}<br>
      <small class="muted">${when(p.days_until_birthday)} · ${fmt(p.next_birthday, { day: "numeric", month: "short" })}${p.turning_age ? ` · cumple ${p.turning_age}` : ""}</small></div></div>`).join("");
  const list = people.filter((p) => !q || `${p.name} ${p.nickname} ${p.likes} ${p.facts}`.toLowerCase().includes(q));
  const grid = $("#people-grid", root);
  grid.innerHTML = list.length ? list.map((p) => {
    const h = hue(p.name);
    return `<article class="card profile">
      <div class="profile__cover" style="--g1:hsl(${h} 70% 60%);--g2:hsl(${(h + 40) % 360} 70% 55%)"></div>
      <div class="profile__id"><span class="avatar avatar--lg">${p.photo_url ? `<img src="${esc(p.photo_url)}" alt="">` : esc(p.emblem)}</span></div>
      <div class="profile__body">
        <div><div class="profile__name">${esc(p.name)}</div>${p.nickname ? `<small class="muted">“${esc(p.nickname)}”</small>` : ""}</div>
        ${p.birthday ? `<div class="profile__row">🎂 ${fmt(p.birthday, { day: "numeric", month: "long" })}
          <span class="spacer"></span><span class="badge${p.days_until_birthday <= 3 ? " badge--warn" : p.days_until_birthday <= 7 ? " badge--accent" : ""}"${p.days_until_birthday <= 3 ? ' role="status"' : ""}>${p.days_until_birthday <= 3 ? "⚠ " : ""}${when(p.days_until_birthday)}</span></div>` : ""}
        ${p.emblem_label ? `<div class="profile__row muted">${esc(p.emblem)} ${esc(p.emblem_label)}</div>` : ""}
        ${p.likes ? `<div class="profile__tags">${split(p.likes).slice(0, 6).map((l) => `<span class="chip">${esc(l)}</span>`).join("")}</div>` : ""}
        ${p.facts ? `<small class="muted" style="white-space:pre-wrap">${esc(p.facts)}</small>` : ""}
      </div>
      <div class="profile__foot"><button class="btn btn--sm" data-edit="${p.id}">Editar</button>
        <button class="btn btn--sm" data-photo="${p.id}">Foto</button><span class="spacer"></span>
        <button class="icon-btn" data-del="${p.id}" aria-label="Eliminar">🗑</button></div>
    </article>`;
  }).join("") : `<div class="empty">${q ? "Sin resultados." : "Añade a tus amigos para recordar sus cumpleaños."}</div>`;
  const find = (id) => people.find((p) => p.id === Number(id));
  $$("[data-edit]", grid).forEach((b) => b.addEventListener("click", () => edit(find(b.dataset.edit))));
  $$("[data-photo]", grid).forEach((b) => b.addEventListener("click", () => photo(find(b.dataset.photo))));
  $$("[data-del]", grid).forEach((b) => b.addEventListener("click", () => remove(find(b.dataset.del))));
}

function changed() { emit("hub:calendar-changed"); load(); }

function edit(p) {
  const isNew = !p.id;
  openModal({
    title: isNew ? "Nueva persona" : `Editar a ${p.name}`,
    body: `
      <div class="form__row">
        <label class="field">Nombre<input name="name" required maxlength="120" value="${esc(p.name || "")}"></label>
        <label class="field">Apodo<input name="nickname" maxlength="60" value="${esc(p.nickname || "")}"></label>
      </div>
      <div class="form__row">
        <label class="field">Cumpleaños<input name="birthday" type="date" value="${esc(p.birthday || "")}"></label>
        <label class="field">Emoji<input name="emblem" required maxlength="16" value="${esc(p.emblem || "🙂")}"></label>
        <label class="field">Rol o relación<input name="emblem_label" maxlength="60" value="${esc(p.emblem_label || "")}" placeholder="Compañera de lab"></label>
      </div>
      <label class="field">Gustos <small>separados por comas</small><textarea name="likes" rows="2" maxlength="4000">${esc(p.likes || "")}</textarea></label>
      <label class="field">Datos para recordar<textarea name="facts" rows="3" maxlength="4000">${esc(p.facts || "")}</textarea></label>`,
    onSubmit: async (form) => {
      const data = Object.fromEntries(["name", "nickname", "emblem", "emblem_label", "likes", "facts"].map((k) => [k, form[k].value.trim()]));
      data.birthday = form.birthday.value || null;
      if (isNew) await api.post("/api/people", data);
      else await api.patch(`/api/people/${p.id}`, data);
      if (data.birthday || p.birthday) toast(data.birthday ? "🎂 Cumpleaños sincronizado en el calendario" : "Cumpleaños quitado del calendario");
      changed();
    },
  });
}

function photo(p) {
  openModal({
    title: `Foto de ${p.name}`,
    body: `<input type="file" name="photo" accept="image/png,image/jpeg,image/webp,image/gif" required>`,
    submit: "Subir",
    actions: p.photo_url ? [{ label: "Quitar foto", className: "btn--danger", onClick: async () => { await api.del(`/api/people/${p.id}/photo`); load(); } }] : [],
    onSubmit: async (form) => {
      const fd = new FormData();
      fd.append("photo", form.photo.files[0]);
      await api.post(`/api/people/${p.id}/photo`, fd);
      load();
    },
  });
}

async function remove(p) {
  if (!(await confirmModal(`Se eliminará la ficha de ${p.name}.`))) return;
  await api.del(`/api/people/${p.id}`).catch((err) => toast(err.message, "error"));
  changed();
}
