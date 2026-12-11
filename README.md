# Workspace Hub

**Entorno académico y de productividad multiplataforma — Web, Docker y Escritorio Windows (`.exe`).**

[![CI](https://github.com/D-D-SanchezVillafane17/Workspace-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/D-D-SanchezVillafane17/Workspace-hub/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy%202-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Windows](https://img.shields.io/badge/Desktop-Windows%20.exe-0078D6?logo=windows&logoColor=white)

---

## Resumen ejecutivo

Workspace Hub reúne en una sola aplicación las herramientas del día a día de un estudiante universitario: notas en Markdown, calendario académico con cálculo de promedios, correo, chat y noticias. Funciona como servidor web, como contenedor Docker endurecido o como aplicación de escritorio nativa para Windows, con aislamiento de datos por usuario y credenciales cifradas en reposo.

---

## Módulos

| Módulo | Inspiración | Funcionalidades clave |
|---|---|---|
| **Notas** | Obsidian | Explorador por etiquetas, pestañas múltiples, barra de formato, vista previa en vivo, contador de palabras, exportación a `.md` y `.pdf` |
| **Calendario + Calculadora Continental** | Google Calendar | Vista mensual con pines, cumpleaños recurrentes, horario semanal y promedio ponderado **C1 20% · EP 25% · C2 20% · EF 35%** |
| **Briefing Diario** | Resumen matutino | Clases del día, eventos, cumpleaños próximos y correos sin leer |
| **Correo IMAP** | Outlook | Conexión por usuario con contraseña de aplicación cifrada con Fernet y asistente de estudio integrado |
| **Chat** | Microsoft Teams | Mensajería entre usuarios registrados con envío de archivos y apuntes Markdown |
| **Noticias RSS** | Microsoft Edge | Feed por categorías (Informática/Ciberseguridad, Ciencia, Actualidad) con modo sin conexión |

---

## Arquitectura y seguridad

| Capa | Tecnología | Detalle |
|---|---|---|
| Backend | `FastAPI` + `Uvicorn` | API REST modular (`app/routers`) y lógica de negocio en `app/services` |
| Persistencia | `SQLite` + `SQLAlchemy 2` | Todas las consultas filtradas por `user_id` |
| Autenticación | `bcrypt` | Hash de contraseñas y sesiones en cookies `HttpOnly` |
| Cifrado | `Fernet` (`cryptography`) | Credenciales IMAP/API cifradas en reposo; clave en `CAMP_SECRET_KEY` o generada en `data/secret.key` |
| Parsing seguro | `defusedxml` | Lectura de RSS protegida contra ataques XML |
| Escritorio | `PyWebView` + `PyInstaller` | Ventana nativa sin consola; datos en `%LOCALAPPDATA%\WorkspaceHub` |
| Contenedor | Docker | Usuario sin privilegios, sistema de archivos de solo lectura, `cap_drop: ALL`, `no-new-privileges` y healthcheck |

---

## Estructura del proyecto

```text
Workspace-hub/
├── app/
│   ├── main.py            # Punto de entrada FastAPI
│   ├── config.py          # Configuración por variables de entorno
│   ├── database.py        # Motor SQLite / sesiones
│   ├── models.py          # Modelos SQLAlchemy
│   ├── schemas.py         # Esquemas Pydantic
│   ├── security.py        # bcrypt, sesiones y Fernet
│   ├── routers/           # auth, notes, events, grades, mail, briefing, ...
│   └── services/          # grades, mail, news, birthdays, study
├── static/                # Frontend (HTML, CSS, JS)
├── tests/                 # Suite pytest
├── desktop.py             # Lanzador PyWebView
├── build_exe.ps1          # Compilación del .exe
├── Dockerfile
├── docker-compose.yml
└── .github/workflows/ci.yml
```

---

## Instalación

### 1. Web (desarrollo)

```bash
python -m venv .venv
# Windows:      .\.venv\Scripts\Activate.ps1
# Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Abrir <http://127.0.0.1:8000>.

### 2. Docker

```bash
docker compose up -d --build
```

Disponible en <http://127.0.0.1:8000>. Los datos persisten en los volúmenes `camp-data` y `camp-uploads`. Variables útiles en `docker-compose.yml`: `CAMP_SECRET_KEY`, `CAMP_SECURE_COOKIES`, `CAMP_OFFLINE_NEWS`, `CAMP_SEED`.

### 3. Escritorio Windows (`.exe`)

```powershell
.\build_exe.ps1
```

El script crea el entorno virtual, instala `requirements.txt` + `requirements-desktop.txt` y genera `dist\WorkspaceHub\WorkspaceHub.exe`.

### Pruebas

```bash
pip install -r requirements-dev.txt
pytest -q
```
