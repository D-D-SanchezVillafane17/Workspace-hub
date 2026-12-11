# Workspace Hub — Entorno Académico y Productividad Multiplataforma

![CI](https://github.com)
![Python](https://shields.io)
![FastAPI](https://shields.io)
![SQLite](https://shields.io)

Aplicación personal de productividad académica y gestión diaria con interfaz digital moderna (inspirada en Obsidian, Google Calendar, Microsoft Teams y Edge), disponible tanto en **modo Web** como en **Aplicación de Escritorio nativa para Windows (.exe)**.

---

## Características Principales

- **Notas en Markdown estilo Obsidian:** Explorador lateral por etiquetas, pestañas múltiples, barra de formato rica, vista previa en vivo, contador de palabras y exportación directa a **.md** y **.pdf**.
- **Calendario y Horario Universitario:** Vista mensual con pines personalizados, sincronización automática de cumpleaños recurrentes y bloque semanal de clases con **Calculadora de Promedios** (C1 20%, EP 25%, C2 20%, EF 35%).
- **Briefing Diario Automático:** Resumen matutino con clases del día, eventos, cumpleaños próximos y correos sin leer.
- **Buzón de Correo IMAP y Guía IA por Perfil:** Conexión segura por usuario mediante contraseñas de aplicación cifradas en reposo y asistente de estudio integrado.
- **Mensajería y Colaboración:** Chat entre usuarios registrados con envío de archivos y apuntes Markdown.
- **Portal de Noticias RSS:** Feed actualizado por categorías (Informática/Ciberseguridad, Ciencia y Actualidad).

---

## Seguridad y Arquitectura

- **Backend:** FastAPI + SQLAlchemy + SQLite con aislamiento estricto de datos por usuario (user_id).
- **Cifrado y Autenticación:** Contraseñas hasheadas con crypt, sesiones con cookies HttpOnly y credenciales IMAP/API cifradas con **Fernet**.
- **Escritorio Nativo:** Empaquetado sin consola mediante PyWebView y PyInstaller, con almacenamiento persistente en %LOCALAPPDATA%\WorkspaceHub.

---

## Instalación y Uso

### 1. Modo Web (Desarrollo / Servidor)
``bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1 | Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
``

### 2. Compilar App de Escritorio (Windows .exe)
``powershell
pip install -r requirements-desktop.txt
.\build_exe.ps1
``

### 3. Ejecutar Pruebas Unitarias
``bash
pytest -q
``
