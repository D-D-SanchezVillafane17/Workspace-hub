// Ambiente de la maqueta: paisaje de fondo, modo día/noche y criaturas pixel art.
const LANDSCAPES = [
  { file: "Paisaje1.jpg", name: "Alba" },
  { file: "Paisaje2.jpg", name: "Lago" },
  { file: "Paisaje3.jpg", name: "Otoño" },
  { file: "Paisaje4.webp", name: "Flores" },
  { file: "Paisaje5.jpg", name: "Sendero" },
];
const STORE_SCENE = "camp:paisaje";
const STORE_THEME = "camp:tema";
const SVG_NS = "http://www.w3.org/2000/svg";

const store = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* modo privado */ } },
};

// ---------------- Pixel art desde cuadrículas ----------------
/** Convierte una cuadrícula de caracteres en <rect> fusionados por fila. */
function pixelGroup(grid, palette, className = "") {
  const g = document.createElementNS(SVG_NS, "g");
  if (className) g.setAttribute("class", className);
  grid.forEach((row, y) => {
    let x = 0;
    while (x < row.length) {
      const ch = row[x];
      if (!palette[ch]) { x += 1; continue; }
      const start = x;
      while (x < row.length && row[x] === ch) x += 1;
      const r = document.createElementNS(SVG_NS, "rect");
      r.setAttribute("x", start);
      r.setAttribute("y", y);
      r.setAttribute("width", x - start);
      r.setAttribute("height", 1);
      r.setAttribute("fill", palette[ch]);
      g.append(r);
    }
  });
  return g;
}

function pixelSVG(width, height, ...groups) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("aria-hidden", "true");
  svg.append(...groups);
  return svg;
}

const BUTTERFLY_OPEN = [
  ".K.......K.",
  "..K.....K..",
  "AAA.KKK.AAA",
  "AaAA.K.AAaA",
  "AAAA.K.AAAA",
  ".AA..K..AA.",
  ".BBB.K.BBB.",
  "..BB...BB..",
];
const BUTTERFLY_CLOSED = [
  ".K.......K.",
  "..K.....K..",
  "...AAKAA...",
  "...AaKaA...",
  "...AAKAA...",
  "....BKB....",
  "....BKB....",
  "...........",
];
const BUTTERFLY_COLORS = [
  { A: "#f28c28", a: "#fff1c9", B: "#d2551e" },   // monarca
  { A: "#7fb6e6", a: "#ffffff", B: "#4a82c0" },   // azul
  { A: "#f6a6c1", a: "#fff4f8", B: "#d76a95" },   // rosa
  { A: "#f5d547", a: "#fffbe0", B: "#d9a81e" },   // limonera
];
const FIREFLY = [
  "..Y..",
  ".YWY.",
  "YWWWY",
  ".YWY.",
  "..Y..",
];

function butterfly(index) {
  const colors = { K: "#3b2112", ...BUTTERFLY_COLORS[index % BUTTERFLY_COLORS.length] };
  // Cada fotograma va en su propio <span>: el aleteo anima la opacidad de
  // elementos HTML (compositor) en vez de repintar el SVG en cada paso.
  const frame = (grid, cls) => {
    const span = document.createElement("span");
    span.className = `wing ${cls}`;
    span.append(pixelSVG(11, 8, pixelGroup(grid, colors)));
    return span;
  };
  const node = document.createElement("div");
  node.className = "critter critter--butterfly";
  node.style.setProperty("--flap", `${(0.34 + Math.random() * 0.2).toFixed(2)}s`);
  node.append(frame(BUTTERFLY_OPEN, "frame-open"), frame(BUTTERFLY_CLOSED, "frame-closed"));
  return node;
}

function firefly() {
  const glow = document.createElement("span");
  glow.className = "glow";
  glow.append(pixelSVG(5, 5, pixelGroup(FIREFLY, { Y: "#ffc93c", W: "#fffbd6" })));
  const node = document.createElement("div");
  node.className = "critter critter--firefly";
  node.style.setProperty("--blink", `${(1.8 + Math.random() * 2).toFixed(2)}s`);
  node.style.setProperty("--delay", `${(-Math.random() * 3).toFixed(2)}s`);
  node.append(glow);
  return node;
}

/** Punto aleatorio pegado a los bordes de la ventana (izquierda, arriba o derecha). */
function edgePoint(side) {
  const w = window.innerWidth;
  const h = window.innerHeight;
  const band = Math.min(140, w * 0.09);
  if (side === "left") return [Math.random() * band, 80 + Math.random() * (h - 160)];
  if (side === "right") return [w - 40 - Math.random() * band, 80 + Math.random() * (h - 160)];
  return [band + Math.random() * (w - band * 2), 10 + Math.random() * 110];
}

function fly(node, { steps = 6, speed = 40, flip = false } = {}) {
  const sides = ["left", "top", "right"];
  const side = sides[Math.floor(Math.random() * sides.length)];
  const points = Array.from({ length: steps }, (_, i) =>
    edgePoint(i % 3 === 2 ? sides[(sides.indexOf(side) + 1) % 3] : side));
  points.push(points[0]);
  let total = 0;
  const frames = points.map(([x, y], i) => {
    const next = points[i + 1] ?? points[1];
    total += i ? Math.hypot(x - points[i - 1][0], y - points[i - 1][1]) : 0;
    const face = flip && next[0] < x ? -1 : 1;
    return { transform: `translate(${x.toFixed(0)}px, ${y.toFixed(0)}px) scaleX(${face})`, distance: total };
  });
  const offsets = frames.map((f) => (total ? f.distance / total : 0));
  const duration = Math.max(8000, (total / speed) * 1000);
  // Movimiento a saltos (~12 pasos/s), como un sprite: más fiel al pixel art
  // y el compositor solo trabaja 12 veces por segundo en vez de 60.
  const keyframes = frames.map((f, i) => {
    const segment = ((offsets[i + 1] ?? 1) - offsets[i]) * duration;
    return { transform: f.transform, offset: offsets[i], easing: `steps(${Math.max(1, Math.round(segment / 83))})` };
  });
  node.animate(keyframes, { duration, iterations: Infinity });
}

function spawnCritters() {
  const host = document.getElementById("critters");
  if (!host) return;
  host.getAnimations?.({ subtree: true }).forEach((a) => a.cancel());
  host.replaceChildren();
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const small = window.innerWidth < 720;
  for (let i = 0; i < (small ? 3 : 6); i += 1) {
    const b = butterfly(i);
    host.append(b);
    fly(b, { steps: 5, speed: 45, flip: true });
  }
  for (let i = 0; i < (small ? 6 : 14); i += 1) {
    const f = firefly();
    host.append(f);
    fly(f, { steps: 4, speed: 14 });
  }
}

// ---------------- Paisajes ----------------
let frontLayer = 0;

function showLandscape(index, { instant = false } = {}) {
  const scene = LANDSCAPES[index] ?? LANDSCAPES[0];
  const layers = document.querySelectorAll(".landscape__photo");
  const url = `url("/fondos/${scene.file}")`;
  const apply = () => {
    const next = instant ? layers[frontLayer] : layers[1 - frontLayer];
    next.style.backgroundImage = url;
    if (!instant) {
      layers[frontLayer].classList.remove("is-front");
      frontLayer = 1 - frontLayer;
    }
    next.classList.add("is-front");
  };
  // Precarga para que el fundido no muestre un hueco.
  const img = new Image();
  img.onload = apply;
  img.onerror = apply;
  img.src = `/fondos/${scene.file}`;

  document.querySelectorAll(".scenery__tab").forEach((tab, i) => {
    tab.setAttribute("aria-checked", String(i === index));
    tab.tabIndex = i === index ? 0 : -1;
  });
  store.set(STORE_SCENE, String(index));
}

function buildSceneryTabs() {
  const group = document.getElementById("scenery");
  const tabs = LANDSCAPES.map((scene, i) => {
    const thumb = document.createElement("span");
    thumb.className = "scenery__thumb";
    thumb.style.backgroundImage = `url("/fondos/${scene.file}")`;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "scenery__tab";
    btn.setAttribute("role", "radio");
    btn.setAttribute("aria-label", `Paisaje ${i + 1}: ${scene.name}`);
    btn.dataset.index = i;
    btn.append(thumb, scene.name);
    return btn;
  });
  group.append(...tabs);
  group.addEventListener("click", (ev) => {
    const tab = ev.target.closest(".scenery__tab");
    if (tab) showLandscape(Number(tab.dataset.index));
  });
  group.addEventListener("keydown", (ev) => {
    if (!["ArrowLeft", "ArrowRight"].includes(ev.key)) return;
    const current = Number(store.get(STORE_SCENE) ?? 0);
    const next = (current + (ev.key === "ArrowRight" ? 1 : -1) + LANDSCAPES.length) % LANDSCAPES.length;
    showLandscape(next);
    group.querySelectorAll(".scenery__tab")[next].focus();
  });
}

// ---------------- Día / noche ----------------
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const toggle = document.getElementById("theme-toggle");
  toggle.setAttribute("aria-pressed", String(theme === "night"));
  toggle.setAttribute("aria-label", theme === "night" ? "Modo noche activo: cambiar a día" : "Modo día activo: cambiar a noche");
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "night" ? "#1c1a33" : "#d9a465");
}

function initialTheme() {
  const saved = store.get(STORE_THEME);
  if (saved === "day" || saved === "night") return saved;
  const hour = new Date().getHours();
  return hour >= 19 || hour < 6 ? "night" : "day";
}

export function init() {
  applyTheme(initialTheme());
  document.getElementById("theme-toggle").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "night" ? "day" : "night";
    applyTheme(next);
    store.set(STORE_THEME, next);
  });

  buildSceneryTabs();
  const saved = Number(store.get(STORE_SCENE));
  showLandscape(Number.isInteger(saved) && saved >= 0 && saved < LANDSCAPES.length ? saved : 0, { instant: true });

  spawnCritters();
  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(spawnCritters, 400);
  });
}
