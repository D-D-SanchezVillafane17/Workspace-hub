// Arranque de la cabaña: enrutado por hash y carga de cada rincón.
import * as ambience from "./ambience.js";
import * as board from "./board.js";
import * as calendar from "./calendar.js";
import * as notebook from "./notebook.js";
import * as people from "./people.js";
import * as wisdom from "./wisdom.js";
import { closeFicha, initFicha } from "./ui.js";

const ROOMS = {
  tablero: board,
  almanaque: calendar,
  cuaderno: notebook,
  bitacora: people,
  rincon: wisdom,
};

function currentRoom() {
  const name = location.hash.replace("#", "");
  return name in ROOMS ? name : "tablero";
}

function show(name) {
  document.querySelectorAll(".room").forEach((room) => { room.hidden = room.dataset.room !== name; });
  document.querySelectorAll(".trail__btn").forEach((btn) => {
    if (btn.dataset.room === name) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
  // Cada rincón se refresca al entrar (los cumpleaños pueden haber cambiado).
  ROOMS[name].load?.();
}

function init() {
  initFicha();
  ambience.init();
  const today = new Date().toLocaleDateString("es", { weekday: "long", day: "numeric", month: "long" });
  document.getElementById("today-label").textContent = `Cabaña de estudio · ${today}`;

  for (const module of Object.values(ROOMS)) module.init();
  document.addEventListener("camp:birthdays-changed", () => calendar.load());

  window.addEventListener("hashchange", () => {
    closeFicha();
    show(currentRoom());
  });
  show(currentRoom());
}

init();
