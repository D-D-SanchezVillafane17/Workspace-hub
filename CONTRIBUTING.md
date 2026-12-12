# Guía de contribución

¡Gracias por tu interés en mejorar **Workspace Hub**! Este documento describe el flujo de trabajo esperado para proponer cambios.

## Requisitos previos

- Python 3.12
- Git

## Configuración del entorno

```powershell
git clone https://github.com/D-D-SanchezVillafane17/Workspace-hub.git
cd Workspace-hub
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Flujo de trabajo

1. Crea una rama descriptiva desde `main`:
   ```bash
   git checkout -b feat/nombre-del-cambio
   ```
2. Realiza cambios pequeños y enfocados.
3. Añade o actualiza pruebas en `tests/` para cubrir el comportamiento nuevo.
4. Ejecuta la suite completa antes de hacer commit (ver abajo).
5. Abre un Pull Request hacia `main` describiendo el *qué* y el *porqué* del cambio.

## Pruebas

La suite usa **pytest** y el `TestClient` de FastAPI (basado en **httpx**).

```powershell
.\.venv\Scripts\python -m pytest -q
```

- Todas las pruebas deben pasar localmente antes de abrir un PR.
- El workflow de GitHub Actions (`.github/workflows/ci.yml`) ejecuta `python -m pytest -q` en cada `push` y `pull_request` sobre `main`; un PR con CI en rojo no se integra.
- Las pruebas no deben depender de servicios externos reales (IMAP, APIs de noticias, etc.): usa *mocks* o *fixtures*.
- Cualquier cambio que afecte autenticación, sesiones o cifrado debe incluir pruebas que verifiquen el aislamiento entre usuarios.

## Convención de commits

Se sigue [Conventional Commits](https://www.conventionalcommits.org/es/):

| Prefijo    | Uso                                         |
|------------|---------------------------------------------|
| `feat:`    | Nueva funcionalidad                         |
| `fix:`     | Corrección de errores                       |
| `docs:`    | Cambios solo en documentación               |
| `test:`    | Añadir o corregir pruebas                   |
| `ci:`      | Cambios en integración continua             |
| `refactor:`| Cambios de código sin alterar comportamiento |
| `chore:`   | Tareas de mantenimiento                     |

## Estilo de código

- Sigue PEP 8 y usa anotaciones de tipo.
- Mantén las funciones pequeñas y con una sola responsabilidad.
- No subas archivos generados ni sensibles (`data/`, `uploads/`, `*.db`, `*.key`, `.env`, `dist/`, `build/`); ya están en `.gitignore`.

## Reporte de vulnerabilidades

No abras issues públicos para problemas de seguridad. Consulta [SECURITY.md](SECURITY.md).
