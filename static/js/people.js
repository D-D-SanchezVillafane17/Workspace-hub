// Bitácora de personas: álbum de Polaroids con cinta washi.
import { api } from "./api.js";
import { MONTHS, closeFicha, el, field, formData, openFicha, parseISODate, seeded, tilt, toast } from "./ui.js";

const EMBLEMS = ["🌲", "🎸", "🔭", "🌿", "🧭", "📚", "☕", "🎨", "⚽", "🐾", "🍄", "🛶", "🔥", "🌙", "🎲", "💻"];
const TAPES = ["", "washi--mint", "washi--sky", "washi--honey"];
const FELT = ["#a4472f", "#4f7a34", "#2f6f8f", "#b8891a", "#6e3b5e"];
const SVG_NS = "http://www.w3.org/2000/svg";
let people = [];

/** Retrato dibujado a crayón cuando aún no hay foto. */
function crayonPortrait(person) {
  const s = seeded(person.name);
  const hues = [[205, 55, 70], [28, 70, 72], [140, 35, 62], [350, 50, 74], [45, 70, 70]];
  const [h, sat, l] = hues[Math.floor(s * hues.length)];
  const skin = ["#f1c9a0", "#d9a075", "#b77a4f", "#8d5a36"][Math.floor(seeded(person.name + "s") * 4)];
  const hair = ["#3b2416", "#6b3b1b", "#1d1a18", "#a0522d", "#c9a24a"][Math.floor(seeded(person.name + "h") * 5)];
  const shirt = `hsl(${(h + 160) % 360} 45% 45%)`;
  const initials = person.name.split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 200 200");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Retrato dibujado de ${person.name}`);
  // Todo el contenido es estático salvo las iniciales, que se insertan con textContent.
  svg.innerHTML = `
    <rect width="200" height="200" fill="hsl(${h} ${sat}% ${l}%)"/>
    <g filter="url(#crayon)">
      <circle cx="160" cy="40" r="22" fill="hsl(45 90% 80%)" opacity=".7"/>
      <path d="M0 160 Q50 130 100 150 T200 140 V200 H0 Z" fill="hsl(${(h + 40) % 360} 30% 40%)" opacity=".5"/>
    </g>
    <g filter="url(#wobble)">
      <path d="M40 200 C44 150 70 132 100 132 C130 132 156 150 160 200 Z" fill="${shirt}" stroke="#2c1d10" stroke-width="3"/>
      <rect x="88" y="112" width="24" height="26" rx="8" fill="${skin}" stroke="#2c1d10" stroke-width="3"/>
      <ellipse cx="100" cy="88" rx="38" ry="42" fill="${skin}" stroke="#2c1d10" stroke-width="3"/>
      <path d="M60 86 C58 50 82 38 102 40 C126 40 144 56 140 86 C130 70 112 62 92 64 C78 66 66 74 60 86 Z" fill="${hair}" stroke="#2c1d10" stroke-width="3"/>
      <circle cx="86" cy="92" r="4" fill="#2c1d10"/><circle cx="114" cy="92" r="4" fill="#2c1d10"/>
      <path d="M86 110 Q100 120 114 110" fill="none" stroke="#2c1d10" stroke-width="3" stroke-linecap="round"/>
      <circle cx="76" cy="104" r="6" fill="#e9776b" opacity=".45"/><circle cx="124" cy="104" r="6" fill="#e9776b" opacity=".45"/>
    </g>
    <text x="16" y="34" font-family="Caveat, cursive" font-size="30" font-weight="700" fill="#2c1d10" opacity=".55"></text>`;
  svg.querySelector("text").textContent = initials;
  return svg;
}

function photo(person) {
  return el("div", { class: "polaroid__photo" },
    person.photo_url ? el("img", { src: person.photo_url, alt: `Foto de ${person.name}`, loading: "lazy" }) : crayonPortrait(person));
}

function birthdayText(p) {
  if (!p.birthday) return "🎂 cumpleaños desconocido";
  const d = parseISODate(p.birthday);
  const when = `${d.getDate()} de ${MONTHS[d.getMonth()]}`;
  if (p.days_until_birthday === 0) return `🎉 ¡Hoy cumple ${p.turning_age}!`;
  if (p.days_until_birthday === 1) return `🎂 ${when} · ¡mañana!`;
  return `🎂 ${when} · faltan ${p.days_until_birthday} días`;
}

function polaroid(p, { asButton = true } = {}) {
  const tag = asButton ? "button" : "div";
  return el(tag, {
    ...(asButton ? { type: "button" } : {}),
    class: "polaroid",
    dataset: { id: p.id },
    style: { "--tilt": tilt(p.id * 7 + p.name, 4), "--tape-tilt": tilt(p.name, 7) },
    "aria-label": asButton ? `Abrir ficha de ${p.name}` : null,
  },
    el("span", { class: `washi ${TAPES[p.id % TAPES.length]}` }),
    photo(p),
    el("p", { class: "polaroid__name" }, p.name),
    p.nickname ? el("div", { class: "polaroid__nick" }, `“${p.nickname}”`) : null,
    el("div", { class: `polaroid__bday${p.days_until_birthday !== null && p.days_until_birthday <= 7 ? " is-soon" : ""}` }, birthdayText(p)),
    el("span", { class: "emblem", title: p.emblem_label || "Emblema", style: { "background-color": FELT[p.id % FELT.length] } }, p.emblem),
  );
}

function render() {
  const grid = document.getElementById("people-grid");
  if (!people.length) {
    grid.replaceChildren(el("p", { class: "day-empty" }, "El álbum está vacío. ¡Pega la primera Polaroid!"));
    return;
  }
  grid.replaceChildren(...people.map((p) => polaroid(p)));
}

export async function load() {
  try {
    people = await api.get("/api/people");
    render();
  } catch (err) {
    toast(`No se pudo abrir la bitácora: ${err.message}`, "error");
  }
}

async function uploadPhoto(id, file) {
  const fd = new FormData();
  fd.append("photo", file);
  return api.post(`/api/people/${id}/photo`, fd);
}

function personForm(person = null) {
  const data = person ?? { name: "", nickname: "", birthday: "", likes: "", facts: "", emblem: "🌲", emblem_label: "" };
  const fileInput = el("input", { type: "file", name: "photo_file", accept: "image/jpeg,image/png,image/webp,image/gif" });
  const form = el("form", { class: "form-grid", autocomplete: "off" },
    field("Nombre", el("input", { name: "name", value: data.name, maxlength: "120", required: true })),
    field("Apodo", el("input", { name: "nickname", value: data.nickname, maxlength: "60" })),
    field("Cumpleaños", el("input", { type: "date", name: "birthday", value: data.birthday ?? "" })),
    field("Emblema", el("input", { name: "emblem", value: data.emblem, maxlength: "16", list: "emblem-list", required: true })),
    el("datalist", { id: "emblem-list" }, EMBLEMS.map((e) => el("option", { value: e }))),
    field("Objeto representativo", el("input", { name: "emblem_label", value: data.emblem_label, maxlength: "60", placeholder: "Su guitarra de viaje" }), "span-2"),
    field("Le gusta…", el("textarea", { name: "likes", maxlength: "4000" }, data.likes), "span-2"),
    field("Datos clave", el("textarea", { name: "facts", maxlength: "4000" }, data.facts), "span-2"),
    field(person?.photo_url ? "Cambiar foto (JPG, PNG, WEBP · máx. 5 MB)" : "Foto (JPG, PNG, WEBP · máx. 5 MB)", fileInput, "span-2"),
    el("div", { class: "form-actions span-2" },
      el("span", { class: "spacer" }),
      el("button", { type: "button", class: "btn-paper", "data-close": true }, "Cancelar"),
      el("button", { type: "submit", class: "btn-carton tx-carton" }, person ? "Guardar ficha" : "Pegar en el álbum"),
    ),
  );
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const { photo_file: _ignored, ...payload } = formData(form);
    payload.birthday = payload.birthday || null;
    try {
      let saved = person ? await api.patch(`/api/people/${person.id}`, payload) : await api.post("/api/people", payload);
      if (fileInput.files[0]) saved = await uploadPhoto(saved.id, fileInput.files[0]);
      closeFicha();
      toast(person ? "Ficha actualizada" : "¡Nueva Polaroid en el álbum! 📸");
      await load();
      document.dispatchEvent(new CustomEvent("camp:birthdays-changed"));
    } catch (err) {
      toast(err.message, "error");
    }
  });
  return form;
}

function openPerson(p) {
  const dl = el("dl", {},
    el("dt", {}, "Cumpleaños"), el("dd", {}, birthdayText(p)),
    el("dt", {}, "Emblema"), el("dd", {}, `${p.emblem} ${p.emblem_label || ""}`.trim()),
    el("dt", {}, "Le gusta"), el("dd", {}, p.likes || "—"),
    el("dt", {}, "Datos clave"), el("dd", {}, p.facts || "—"),
  );
  const actions = el("div", { class: "form-actions" },
    el("button", { type: "button", class: "btn-paper btn-paper--danger", onclick: async () => {
      if (!window.confirm(`¿Despegar la Polaroid de ${p.name}?`)) return;
      try {
        await api.del(`/api/people/${p.id}`);
        closeFicha();
        toast("Polaroid retirada del álbum");
        await load();
        document.dispatchEvent(new CustomEvent("camp:birthdays-changed"));
      } catch (err) { toast(err.message, "error"); }
    } }, "Quitar del álbum"),
    p.photo_url ? el("button", { type: "button", class: "btn-paper", onclick: async () => {
      try {
        await api.del(`/api/people/${p.id}/photo`);
        toast("Foto retirada");
        await load();
        openPerson(people.find((x) => x.id === p.id));
      } catch (err) { toast(err.message, "error"); }
    } }, "Quitar foto") : null,
    el("span", { class: "spacer" }),
    el("button", { type: "button", class: "btn-carton tx-carton", onclick: () => openFicha(`Editar a ${p.name}`, personForm(p)) }, "✎ Editar"),
  );
  openFicha(p.nickname ? `${p.name} · “${p.nickname}”` : p.name,
    el("div", {}, el("div", { class: "person-sheet" }, polaroid(p, { asButton: false }), dl), actions));
}

export function init() {
  document.getElementById("btn-new-person").addEventListener("click", () => openFicha("Nueva Polaroid", personForm()));
  document.getElementById("people-grid").addEventListener("click", (ev) => {
    const card = ev.target.closest(".polaroid");
    if (!card) return;
    const person = people.find((p) => p.id === Number(card.dataset.id));
    if (person) openPerson(person);
  });
  return load();
}
