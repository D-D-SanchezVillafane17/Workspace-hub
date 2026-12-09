import { api } from "./api.js";
import { $, esc, toast } from "./ui.js";

const AI_PROVIDERS = { local: "Modo local (sin clave)", anthropic: "Anthropic", openai: "OpenAI / compatible", gemini: "Google Gemini" };
let root;

export function init(u) {

  root = $("#view-ajustes");
  root.innerHTML = `
    <div class="page">
      <div class="page__head"><h1>Ajustes</h1></div>
      <div class="settings">
        <section class="card">
          <div class="card__head"><h3>Cuenta y apariencia</h3></div>
          <div class="card__body">
            <div class="status-line"><strong>${esc(u.display_name || u.username)}</strong><span class="muted">@${esc(u.username)}</span></div>
            <div class="toolbar"><span>Tema</span><span class="spacer"></span>
              <div class="segmented"><button data-theme-set="light">☀ Claro</button><button data-theme-set="dark">☾ Oscuro</button></div></div>
            <p class="muted small">Tus notas, horario, calendario y contactos son privados de tu cuenta.</p>
          </div>
        </section>
        <section class="card">
          <div class="card__head"><h3>Correo (IMAP)</h3><span class="status-line"><span class="status-dot" id="mail-dot"></span><span id="mail-state" class="muted"></span></span></div>
          <form class="card__body form" id="mail-form">
            <div class="form__row">
              <label class="field">Proveedor<select name="provider"><option value="gmail">Gmail</option><option value="outlook">Outlook</option></select></label>
              <label class="field">Correo<input name="email" type="email" required maxlength="160" autocomplete="email"></label>
            </div>
            <label class="field">Contraseña de aplicación <small>Se guarda cifrada; no es tu contraseña normal.</small>
              <input name="app_password" type="password" required minlength="4" maxlength="200" autocomplete="off"></label>
            <label class="field">Palabras clave de universidad<input name="keywords" maxlength="300"></label>
            <div class="toolbar"><button type="button" class="btn btn--danger" id="mail-off" hidden>Desconectar</button><span class="spacer"></span>
              <button class="btn btn--primary">Conectar</button></div>
          </form>
        </section>
        <section class="card">
          <div class="card__head"><h3>Guía de estudio IA</h3><span class="badge" id="ai-state"></span></div>
          <form class="card__body form" id="ai-form-cfg">
            <div class="form__row">
              <label class="field">Proveedor<select name="provider">${Object.entries(AI_PROVIDERS).map(([k, l]) => `<option value="${k}">${l}</option>`).join("")}</select></label>
              <label class="field">Modelo <small>opcional</small><input name="model" maxlength="80" pattern="[A-Za-z0-9._:\\-]*" class="mono"></label>
            </div>
            <label class="field" id="ai-key-field">API key <small id="ai-key-hint"></small><input name="api_key" type="password" maxlength="300" autocomplete="off"></label>
            <div class="toolbar"><span class="spacer"></span><button class="btn btn--primary">Guardar</button></div>
          </form>
        </section>
      </div>
    </div>`;
  root.querySelectorAll("[data-theme-set]").forEach((b) => b.addEventListener("click", () => {
    if (document.documentElement.dataset.theme !== b.dataset.themeSet) $("#theme-toggle").click();
    syncTheme();
  }));
  $("#theme-toggle").addEventListener("click", () => setTimeout(syncTheme));
  $("#mail-form", root).addEventListener("submit", saveMail);
  $("#mail-off", root).addEventListener("click", disconnectMail);
  const ai = $("#ai-form-cfg", root);
  ai.addEventListener("submit", saveAI);
  ai.provider.addEventListener("change", () => { $("#ai-key-field", root).hidden = ai.provider.value === "local"; });
}

function syncTheme() {
  root.querySelectorAll("[data-theme-set]").forEach((b) =>
    b.setAttribute("aria-selected", String(b.dataset.themeSet === document.documentElement.dataset.theme)));
}

export async function load() {
  syncTheme();
  const [mail, ai] = await Promise.all([api.get("/api/mail").catch(() => null), api.get("/api/ai").catch(() => null)]);
  if (mail) renderMail(mail);
  if (ai) renderAI(ai);
}

function renderMail(s) {
  const form = $("#mail-form", root);
  $("#mail-dot", root).classList.toggle("on", s.connected);
  $("#mail-state", root).textContent = s.connected ? s.email : "Sin conectar";
  $("#mail-off", root).hidden = !s.connected;
  if (s.provider) form.provider.value = s.provider;
  if (s.email) form.email.value = s.email;
  form.keywords.value = s.keywords || "universidad, .edu, curso, examen, profesor, matrícula";
  form.app_password.value = "";
  form.app_password.placeholder = s.connected ? "•••••••• (escribe una nueva para cambiarla)" : "abcd efgh ijkl mnop";
}

function renderAI(s) {
  const form = $("#ai-form-cfg", root);
  form.provider.value = s.provider;
  form.model.value = s.model || "";
  form.api_key.value = "";
  $("#ai-key-hint", root).textContent = s.has_key ? `Guardada (${s.key_hint}). Déjala vacía para conservarla.` : "";
  $("#ai-key-field", root).hidden = s.provider === "local";
  $("#ai-state", root).textContent = AI_PROVIDERS[s.provider];
}

async function saveMail(ev) {
  ev.preventDefault();
  const form = ev.target;
  if (!form.reportValidity()) return;
  const btn = form.querySelector(".btn--primary");
  btn.disabled = true;
  try {
    renderMail(await api.put("/api/mail", {
      provider: form.provider.value, email: form.email.value.trim(),
      app_password: form.app_password.value, keywords: form.keywords.value.trim(),
    }));
    toast("Correo conectado");
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
}

async function disconnectMail() {
  try {
    await api.del("/api/mail");
    renderMail({ connected: false });
    toast("Correo desconectado");
  } catch (err) {
    toast(err.message, "error");
  }
}

async function saveAI(ev) {
  ev.preventDefault();
  const form = ev.target;
  if (!form.reportValidity()) return;
  try {
    renderAI(await api.put("/api/ai", { provider: form.provider.value, model: form.model.value.trim(), api_key: form.api_key.value || null }));
    toast("Guía de estudio actualizada");
  } catch (err) {
    toast(err.message, "error");
  }
}
