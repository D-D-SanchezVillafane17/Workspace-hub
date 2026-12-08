# Campamento Base · cozy-camp-hub

Cabaña de estudio acogedora con estética de **maqueta artesanal**: cartón kraft, papel, fieltro cosido y corcho con contorno crema tipo sticker, generados con texturas SVG procedurales (`feTurbulence` + `feColorMatrix`) y sombras en capas. Detalles puntuales en **pixel art** (`image-rendering: pixelated`): farol en la cabecera, libro en el Cuaderno, mariposas de día y luciérnagas de noche.

- **Paisajes:** cinco fotos de `app/static/fondos/` (servidas en `/fondos/`) detrás de la maqueta; se eligen con las pestañas de cartulina de la cabecera.
- **Día / Noche:** interruptor en la cabecera; la noche oscurece el paisaje con luna, estrellas y luz de fogata. La elección y el paisaje se recuerdan en `localStorage`.

## Rincones (Fase 1)

| Rincón | Qué hace |
|---|---|
| **Tablero de corcho** | Horario universitario en post-its. Los de un mismo bloque se apilan girados; al tocar la hoja de arriba se despega en 3D y deja ver la siguiente (el orden se guarda). |
| **Almanaque de pared** | Vista mensual con pines 🎂 ⛺ 📚 🎸. Cada día abre una ficha de cartulina. Los cumpleaños de la bitácora aparecen solos. |
| **Cuaderno de campo** | Hojas rayadas o cuadriculadas, separadores de fieltro por etiqueta y búsqueda instantánea. |
| **Bitácora de personas** | Polaroids con cinta washi, foto real (`uploads/`), cumpleaños, gustos, datos clave y emblema. |
| **Rincón de sabiduría** | Fichas de datos curiosos (cuántica, universo, cultura) y la Gaceta con RSS reales; sin conexión usa una edición de archivo local. |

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

La API documentada está en `/docs`.
