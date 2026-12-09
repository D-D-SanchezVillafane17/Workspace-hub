import { api, ApiError } from "./api.js";
import { $, $$ } from "./ui.js";

let mode = "login";

function setMode(next) {
  mode = next;
  const form = $("#auth-form");
  $$("#auth [data-mode]").forEach((tab) => tab.setAttribute("aria-selected", String(tab.dataset.mode === next)));
  $$("[data-only='register']", form).forEach((node) => { node.hidden = next !== "register"; });
  form.password.autocomplete = next === "register" ? "new-password" : "current-password";
  form.password.minLength = next === "register" ? 8 : 1;
  $("#auth-submit").textContent = next === "register" ? "Crear cuenta" : "Entrar";
  $("#auth-error").textContent = "";
}

export function waitForLogin() {
  document.documentElement.dataset.auth = "out";
  const form = $("#auth-form");
  setMode("login");
  form.username.focus();
  return new Promise((resolve) => {
    $$("#auth [data-mode]").forEach((tab) => { tab.onclick = () => setMode(tab.dataset.mode); });
    form.onsubmit = async (ev) => {
      ev.preventDefault();
      const error = $("#auth-error");
      error.textContent = "";
      if (!form.reportValidity()) return;
      const button = $("#auth-submit");
      button.disabled = true;
      try {
        const payload = { username: form.username.value.trim(), password: form.password.value };
        if (mode === "register") payload.display_name = form.display_name.value.trim();
        const user = await api.post(mode === "register" ? "/api/auth/register" : "/api/auth/login", payload);
        form.reset();
        resolve(user);
      } catch (err) {
        error.textContent = err instanceof ApiError && err.status === 422 && mode === "register"
          ? "Usuario de 3 a 24 caracteres (letras, números, . _ -) y contraseña de 8 o más."
          : err.message;
      } finally {
        button.disabled = false;
      }
    };
  });
}

export async function currentUser() {
  try {
    return await api.get("/api/auth/me");
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) return null;
    throw err;
  }
}

export async function logout() {
  await api.post("/api/auth/logout").catch(() => {});
  location.hash = "";
  location.reload();
}
