import { api } from "./api.js";
import { currentUser, logout, waitForLogin } from "./auth.js";
import * as calendar from "./calendar.js";
import * as chat from "./chat.js";
import * as home from "./home.js";
import * as mail from "./mail.js";
import * as news from "./news.js";
import * as notes from "./notes.js";
import * as people from "./people.js";
import * as schedule from "./schedule.js";
import * as settings from "./settings.js";
import { $, $$, avatarStyle, initials, toast } from "./ui.js";

const ROUTES = {
  inicio: [home, "Inicio"],
  notas: [notes, "Notas"],
  calendario: [calendar, "Calendario"],
  horario: [schedule, "Creador de horarios"],
  chat: [chat, "Chat"],
  noticias: [news, "Noticias"],
  personas: [people, "Personas"],
  correo: [mail, "Correo"],
  ajustes: [settings, "Ajustes"],
};
let active = null;

const routeName = () => {
  const name = location.hash.slice(1).split("/")[0];
  return name in ROUTES ? name : "inicio";
};

function show(name) {
  if (active && active !== name) ROUTES[active][0].leave?.();
  active = name;
  $$(".view").forEach((v) => v.classList.toggle("is-active", v.dataset.view === name));
  $$(".nav__item").forEach((a) => {
    if (a.dataset.route === name) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  $("#page-title").textContent = ROUTES[name][1];
  ROUTES[name][0].load?.();
}

function syncThemeSwitch() {
  const dark = document.documentElement.dataset.theme === "dark";
  $("#theme-toggle").setAttribute("aria-checked", String(dark));
}

export function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("theme", theme);
  syncThemeSwitch();
}

async function pollUnread() {
  try {
    const { friends, incoming } = await api.get("/api/friends");
    const total = friends.reduce((n, f) => n + f.unread, 0) + incoming.length;
    const badge = $("#chat-badge");
    badge.hidden = total === 0;
    badge.textContent = total;
  } catch { /* sin conexión: se reintenta en el siguiente ciclo */ }
}

function open(user) {
  document.documentElement.dataset.auth = "in";
  const name = user.display_name || user.username;
  $("#user-name").textContent = name;
  $("#user-handle").textContent = `@${user.username}`;
  const avatar = $("#user-avatar");
  avatar.textContent = initials(name);
  avatar.style.cssText = avatarStyle(user.username);
  document.title = `${name} · Hub`;
  $("#today-label").textContent = new Date().toLocaleDateString("es", { weekday: "long", day: "numeric", month: "long" });

  for (const [mod] of Object.values(ROUTES)) mod.init(user);
  $("#btn-logout").addEventListener("click", logout);
  $("#theme-toggle").addEventListener("click", () =>
    setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  syncThemeSwitch();
  window.addEventListener("hashchange", () => show(routeName()));
  show(routeName());
  pollUnread();
  setInterval(pollUnread, 10000);
}

async function boot() {
  let user = null;
  try {
    user = await currentUser();
  } catch (err) {
    toast(`El servidor no responde: ${err.message}`, "error");
  }
  if (!user) user = await waitForLogin();
  open(user);
  document.addEventListener("camp:unauthorized", () => location.reload(), { once: true });
}

boot();
