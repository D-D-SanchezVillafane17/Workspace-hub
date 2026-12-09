import { api } from "./api.js";
import { $, $$, esc, hue, toast } from "./ui.js";

const CATS = {
  ciberseguridad: { label: "Ciberseguridad e Informática", icon: "🛡️", g: ["#4f46e5", "#0ea5e9"] },
  ciencia: { label: "Ciencia", icon: "🔬", g: ["#059669", "#22d3ee"] },
  actualidad: { label: "Actualidad", icon: "🌐", g: ["#ea580c", "#e11d48"] },
};
let root;
let category = "ciberseguridad";
const cache = new Map();

export function init() {
  root = $("#view-noticias");
  root.innerHTML = `
    <div class="page">
      <div class="page__head"><h1>Noticias</h1><span class="badge" id="news-live"></span><span class="spacer"></span>
        <button class="btn" id="news-refresh">↻ Actualizar</button></div>
      <nav class="underline-tabs">${Object.entries(CATS).map(([k, c]) => `<button data-cat="${k}">${c.label}</button>`).join("")}</nav>
      <div class="news" id="news-grid"></div>
    </div>`;
  $$("[data-cat]", root).forEach((b) => b.addEventListener("click", () => { category = b.dataset.cat; load(); }));
  $("#news-refresh", root).addEventListener("click", () => { cache.delete(category); load(); });
}

function card(item, i, cat) {
  const hero = i === 0;
  const variant = hero ? " news-card--hero" : item.image || i < 3 || i % 4 === 0 ? "" : " news-card--text";
  const h = hue(item.source);
  const date = item.published ? new Date(item.published) : null;
  const when = date && !Number.isNaN(+date) ? date.toLocaleDateString("es", { day: "numeric", month: "short" }) : "";
  return `<a class="card news-card${variant}" href="${esc(item.link)}" target="_blank" rel="noopener noreferrer">
    <div class="news-card__img" style="--g1:${cat.g[0]};--g2:hsl(${h} 65% 50%)">
      <div class="news-card__art">${hero ? "" : `<b>${esc((item.source || "?")[0].toUpperCase())}</b>`}<span class="news-card__src">${esc(item.source)}</span></div>
      ${item.image ? `<img src="${esc(item.image)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">` : ""}
      ${hero ? `<div class="news-card__overlay"><span>${esc(item.title)}</span></div>` : ""}
    </div>
    <div class="news-card__body">
      <span class="eyebrow">${esc(cat.label)}</span>
      ${hero ? `<p>${esc(item.summary)}</p>` : `<h3>${esc(item.title)}</h3><p>${esc(item.summary)}</p>`}
    </div>
    <div class="news-card__foot"><span class="avatar avatar--sm" style="width:18px;height:18px;font-size:9px;background:hsl(${h} 60% 50%)">${esc(item.source[0] || "?")}</span>
      ${esc(item.source)}<span class="spacer"></span>${when}</div>
  </a>`;
}

export async function load() {
  $$("[data-cat]", root).forEach((b) => b.classList.toggle("is-active", b.dataset.cat === category));
  const grid = $("#news-grid", root);
  const cat = CATS[category];
  if (!cache.has(category)) {
    grid.innerHTML = `<p class="muted">Cargando titulares…</p>`;
    cache.set(category, api.get(`/api/news?category=${category}&limit=12`).catch((err) => { cache.delete(category); toast(err.message, "error"); return null; }));
  }
  const edition = await cache.get(category);
  if (!edition || edition.category !== category) return;
  $("#news-live", root).textContent = edition.live ? "● En vivo" : "Edición sin conexión";
  $("#news-live", root).className = `badge${edition.live ? " badge--accent" : ""}`;
  grid.innerHTML = edition.items.length ? edition.items.map((it, i) => card(it, i, cat)).join("") : `<div class="empty">Sin titulares por ahora.</div>`;
  $$(".news-card__img img", grid).forEach((img) => {
    const drop = () => img.remove();
    img.addEventListener("error", drop, { once: true });
    img.addEventListener("load", () => { if (img.naturalWidth < 40) drop(); }, { once: true });
  });
}
