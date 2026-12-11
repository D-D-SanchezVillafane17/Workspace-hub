"""Configuración leída del entorno (sin dependencias extra)."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    USER_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "WorkspaceHub"
    USER_DIR.mkdir(parents=True, exist_ok=True)
    DEFAULT_DATA_DIR = USER_DIR / "data"
    DEFAULT_UPLOAD_DIR = USER_DIR / "uploads"
    STATIC_DIR = BUNDLE_DIR / "static"
    TEMPLATES_DIR = BUNDLE_DIR / "app" / "templates"
else:
    DEFAULT_DATA_DIR = BASE_DIR / "data"
    DEFAULT_UPLOAD_DIR = BASE_DIR / "uploads"
    STATIC_DIR = BASE_DIR / "static"
    TEMPLATES_DIR = BASE_DIR / "app" / "templates"


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


@dataclass(slots=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("CAMP_DATA_DIR", DEFAULT_DATA_DIR)))
    upload_dir: Path = field(default_factory=lambda: Path(os.environ.get("CAMP_UPLOAD_DIR", DEFAULT_UPLOAD_DIR)))
    static_dir: Path = STATIC_DIR
    seed: bool = field(default_factory=lambda: _flag("CAMP_SEED", True))
    offline_news: bool = field(default_factory=lambda: _flag("CAMP_OFFLINE_NEWS", False))
    max_upload_bytes: int = field(default_factory=lambda: int(os.environ.get("CAMP_MAX_UPLOAD_MB", "5")) * 1024 * 1024)
    database_url: str | None = field(default_factory=lambda: os.environ.get("CAMP_DATABASE_URL"))
    # Fase 2: cabañas multiusuario
    secret_key: str | None = field(default_factory=lambda: os.environ.get("CAMP_SECRET_KEY"))
    secure_cookies: bool = field(default_factory=lambda: _flag("CAMP_SECURE_COOKIES", False))
    session_days: int = field(default_factory=lambda: int(os.environ.get("CAMP_SESSION_DAYS", "14")))
    max_share_bytes: int = field(default_factory=lambda: int(os.environ.get("CAMP_MAX_SHARE_MB", "10")) * 1024 * 1024)

    @property
    def db_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'camp.db').as_posix()}"
