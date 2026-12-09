# Hub · cozy-camp-hub

Workspace digital de estudio, limpio y moderno: barra lateral, tarjetas blancas con sombras suaves, tipografía **Inter** / **JetBrains Mono** y modo **claro / oscuro** (se recuerda en `localStorage`). Frontend en JS modular sin dependencias (`static/`), backend FastAPI + SQLite.

| Sección | Qué hace |
|---|---|
| **Inicio** | Saludo, caja de prompt a la **Guía de Estudio IA** (Explicar · Resumir notas · Ayuda universitaria) y accesos rápidos: clases de hoy, próximos eventos, notas recientes. |
| **Notas** | Estilo Obsidian: árbol por etiquetas, pestañas múltiples, editor **Markdown** con barra de formato, vista Editar / Dividir / Vista, `[[enlaces]]` entre notas y autoguardado. |
| **Calendario** | Estilo Google Calendar: vistas Mes / Semana, mini-calendario y filtros por categoría (🎂 Cumpleaños, 🎓 Universidad, 🎯 Actividades, 🌿 Libre). Los cumpleaños de Personas aparecen solos. |
| **Horario** | Creador de horarios Lunes–Sábado por horas: curso, tipo, aula, docente y color. Los bloques que comparten hora se apilan con animación y se rotan (el orden se guarda). |
| **Chat** | Estilo Teams: contactos por `@usuario` con invitaciones, burbujas, adjuntos con vista previa/descarga (validados por sus bytes, máx. 10 MB), pestaña Archivos y apuntes Markdown compartibles que el otro puede guardar. |
| **Noticias** | Rejilla tipo MSN con RSS reales: Ciberseguridad e Informática, Ciencia y Actualidad (edición local sin conexión). |
| **Personas** | Fichas de perfil con foto, cumpleaños, gustos y datos clave. |
| **Correo** | Bandeja IMAP (Gmail/Outlook, contraseña de aplicación cifrada con Fernet) con filtros Todos · Universidad · Importantes · No leídos. |
| **Ajustes** | Tema, conexión IMAP y proveedor de IA (modo local o API key propia de Anthropic, OpenAI o Gemini, cifrada). |

Seguridad: contraseñas con **bcrypt**, sesión en cookie **HttpOnly + SameSite=Lax** (`Secure` con `CAMP_SECURE_COOKIES=true`), datos aislados por `user_id` y `/uploads` privado.

La primera cuenta que se registra hereda los datos que hubiera de la Fase 1; las siguientes llegan con una cabaña amueblada de ejemplo (si `CAMP_SEED=true`).

## Desarrollo local

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows
.venv/Scripts/python -m uvicorn app.main:app --reload
# http://127.0.0.1:8000
.venv/Scripts/python -m pytest
```

## Docker

```bash
docker compose up -d --build
# http://127.0.0.1:8000
```

SQLite y las fotos viven en los volúmenes `camp-data` y `camp-uploads`. El contenedor corre como `appuser` (sin root), con sistema de archivos de solo lectura y sin capacidades.

## Variables de entorno

| Variable | Por defecto | Uso |
|---|---|---|
| `CAMP_DATA_DIR` | `./data` | Carpeta de `camp.db` |
| `CAMP_UPLOAD_DIR` | `./uploads` | Fotos subidas |
| `CAMP_SEED` | `true` | Siembra datos de ejemplo si la base está vacía |
| `CAMP_OFFLINE_NEWS` | `false` | Gaceta solo con la edición de archivo |
| `CAMP_MAX_UPLOAD_MB` | `5` | Tamaño máximo de foto |
| `CAMP_MAX_SHARE_MB` | `10` | Tamaño máximo de archivo en la Fogata |
| `CAMP_SECRET_KEY` | *(generada)* | Clave Fernet para cifrar contraseñas de aplicación y API keys. Si falta, se crea `data/secret.key`: **respáldala con la base**, sin ella no se pueden descifrar los secretos guardados. |
| `CAMP_SECURE_COOKIES` | `false` | Pon `true` al servir por HTTPS |
| `CAMP_SESSION_DAYS` | `14` | Duración de la sesión |

La API documentada está en `/docs`.
