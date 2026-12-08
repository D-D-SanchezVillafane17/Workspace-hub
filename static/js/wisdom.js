// Rincón de sabiduría: fichas de datos curiosos y la Gaceta del Campamento.
import { api } from "./api.js";
import { el, toast } from "./ui.js";

const FACT_LABEL = { cuantica: "Física Cuántica", universo: "Astronomía", cultura: "Cultura General" };
const state = { factCat: "", lastFact: null, newsCat: "ciberseguridad", newsLoaded: false };
const $ = (id) => document.getElementById(id);

function showFact(fact) {
  $("fact-cat").textContent = FACT_LABEL[fact.category];
  $("fact-title").textContent = fact.title;
  $("fact-text").textContent = fact.text;
  $("fact-source").textContent = `Fuente: ${fact.source}`;
  state.lastFact = fact.id;
}

async function nextFact(animate = true) {
  const params = new URLSearchParams();
  if (state.factCat) params.set("category", state.factCat);
  if (state.lastFact) params.set("exclude", state.lastFact);
  try {
    const fact = await api.get(`/api/facts/random?${params}`);
    const card = $("fact-card");
    if (!animate) return showFact(fact);
    card.classList.remove("is-flipping");
    void card.offsetWidth; // reinicia la animación
    card.classList.add("is-flipping");
    setTimeout(() => showFact(fact), 320); // cambia el texto cuando la ficha está de canto
  } catch (err) {
    toast(err.message, "error");
  }
}

function newsArticle(item, lead) {
  const by = [item.source, item.published].filter(Boolean).join(" · ");
  return el("article", { class: `news${lead ? " news--lead" : ""}` },
    el("h4", {}, el("a", { href: item.link, target: "_blank", rel: "noopener noreferrer" }, item.title)),
    by ? el("p", { class: "news__by" }, by) : null,
    item.summary ? el("p", { class: "news__text" }, item.summary) : null,
    el("a", { class: "news__more", href: item.link, target: "_blank", rel: "noopener noreferrer" }, "Continúa en la fuente →"),
  );
}

async function loadNews() {
  const cols = $("gazette-columns");
  cols.replaceChildren(el("p", { class: "gazette__loading" }, "Las rotativas están imprimiendo la edición…"));
  try {
    const edition = await api.get(`/api/news?category=${state.newsCat}&limit=9`);
    $("gazette-wire").textContent = edition.live
      ? `Cables recibidos hoy · Sección ${edition.label}`
      : `Edición de archivo (sin conexión a los cables) · ${edition.label}`;
    cols.replaceChildren(...edition.items.map((item, i) => newsArticle(item, i === 0)));
    state.newsLoaded = true;
  } catch (err) {
    cols.replaceChildren(el("p", { class: "gazette__loading" }, "La imprenta se atascó. Inténtalo de nuevo en un rato."));
    toast(err.message, "error");
  }
}

export function load() {
  if (!state.newsLoaded) loadNews();
}

export function init() {
  $("gazette-date").textContent = new Date().toLocaleDateString("es", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  $("btn-next-fact").addEventListener("click", () => nextFact());
  document.querySelector(".fact-drawer").addEventListener("click", (ev) => {
    const chip = ev.target.closest(".felt-chip");
    if (!chip) return;
    document.querySelectorAll(".fact-drawer .felt-chip").forEach((c) => c.classList.toggle("is-active", c === chip));
    state.factCat = chip.dataset.cat;
    nextFact();
  });
  document.querySelector(".gazette__sections").addEventListener("click", (ev) => {
    const tab = ev.target.closest(".gazette__tab");
    if (!tab || tab.dataset.cat === state.newsCat) return;
    document.querySelectorAll(".gazette__tab").forEach((t) => t.classList.toggle("is-active", t === tab));
    state.newsCat = tab.dataset.cat;
    loadNews();
  });
  return nextFact(false);
}
