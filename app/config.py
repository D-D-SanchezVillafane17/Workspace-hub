"""Configuración leída del entorno (sin dependencias extra)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


@dataclass(slots=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("CAMP_DATA_DIR", BASE_DIR / "data")))
    upload_dir: Path = field(default_factory=lambda: Path(os.environ.get("CAMP_UPLOAD_DIR", BASE_DIR / "uploads")))
    static_dir: Path = BASE_DIR / "static"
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
