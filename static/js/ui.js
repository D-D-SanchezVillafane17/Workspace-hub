// Utilidades de interfaz: creación segura de nodos, ficha, notitas, pines.

/** Crea un elemento. Los textos siempre van por textContent (nunca innerHTML). */
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "dataset") Object.assign(node.dataset, value);
    else if (key === "style" && typeof value === "object") {
      for (const [p, v] of Object.entries(value)) node.style.setProperty(p, v);
    } else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2), value);
    else if (value === true) node.setAttribute(key, "");
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

const SVG_NS = "http://www.w3.org/2000/svg";

/** Chincheta 3D desde el sprite. color: red | green | blue | yellow | brass */
export function pushpin(color = "red") {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", `pushpin pushpin--${color}`);
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("viewBox", "0 0 40 56");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", "#pushpin");
  svg.append(use);
  return svg;
}

/** Ruido determinista a partir de un número o texto (para inclinaciones). */
export function seeded(seed) {
  let h = 2166136261;
  for (const ch of String(seed)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return ((h >>> 0) % 1000) / 1000;
}
export const tilt = (seed, max = 3) => `${((seeded(seed) * 2 - 1) * max).toFixed(2)}deg`;

// ---------- Ficha de cartulina (diálogo) ----------
const dialog = () => document.getElementById("ficha");

export function openFicha(title, body) {
  const d = dialog();
  document.getElementById("ficha-title").textContent = title;
  const holder = document.getElementById("ficha-body");
  holder.replaceChildren(body);
  if (!d.open) d.showModal();
  const first = holder.querySelector("input, select, textarea, button");
  first?.focus();
}

export function closeFicha() {
  const d = dialog();
  if (d.open) d.close();
}

export function initFicha() {
  const d = dialog();
  d.addEventListener("click", (ev) => {
    if (ev.target === d || ev.target.closest("[data-close]")) closeFicha();
  });
}

// ---------- Notitas emergentes ----------
export function toast(message, kind = "ok") {
  const host = document.getElementById("toasts");
  const node = el("div", { class: `toast${kind === "error" ? " toast--error" : ""}` }, message);
  host.append(node);
  setTimeout(() => {
    node.classList.add("is-leaving");
    node.addEventListener("animationend", () => node.remove(), { once: true });
  }, kind === "error" ? 4200 : 2600);
}

// ---------- Fechas en español ----------
export const MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
export const DAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];

export function parseISODate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}
export function toISODate(date) {
  const p = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}`;
}
export function longDate(iso) {
  return parseISODate(iso).toLocaleDateString("es", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
}
export function shortDate(iso) {
  const d = parseISODate(iso);
  return `${d.getDate()} de ${MONTHS[d.getMonth()]}`;
}

/** Campo de formulario manuscrito. */
export function field(label, input, extraClass = "") {
  return el("label", { class: `field ${extraClass}`.trim() }, label, input);
}

/** Lee un <form> a objeto, convirtiendo vacíos en "". */
export function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

export function confirmPaper(message) {
  // confirm nativo: simple y accesible
  return window.confirm(message);
}
