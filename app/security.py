"""Cabañas privadas: contraseñas bcrypt, sesiones con cookie HttpOnly y cifrado Fernet."""
from __future__ import annotations

import hashlib
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .database import get_db
from .models import SessionToken, User

COOKIE_NAME = "camp_session"

# Hash de una contraseña cualquiera: se compara contra él cuando el usuario no
# existe para que el tiempo de respuesta no delate qué nombres están registrados.
_DUMMY_HASH = bcrypt.hashpw(b"fogata-sin-dueno", bcrypt.gensalt(rounds=12))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, hashed: str | None) -> bool:
    target = hashed.encode("ascii") if hashed else _DUMMY_HASH
    ok = bcrypt.checkpw(password.encode("utf-8"), target)
    return ok and hashed is not None


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def _aware(moment: datetime) -> datetime:
    # SQLite devuelve fechas sin zona: se guardaron en UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def start_session(db: Session, request: Request, response: Response, user: User) -> None:
    settings = request.app.state.settings
    now = datetime.now(timezone.utc)
    db.execute(delete(SessionToken).where(SessionToken.expires_at < now))
    token = secrets.token_urlsafe(32)
    db.add(SessionToken(token_hash=_token_hash(token), user_id=user.id,
                        expires_at=now + timedelta(days=settings.session_days)))
    db.commit()
    response.set_cookie(
        COOKIE_NAME, token,
        max_age=settings.session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
    )


def end_session(db: Session, request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        db.execute(delete(SessionToken).where(SessionToken.token_hash == _token_hash(token)))
        db.commit()
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax",
                           secure=request.app.state.settings.secure_cookies)


def user_from_request(request: Request, db: Session) -> User | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token or len(token) > 128:
        return None
    try:
        hashed = _token_hash(token)
    except UnicodeEncodeError:
        return None
    row = db.get(SessionToken, hashed)
    if row is None or _aware(row.expires_at) < datetime.now(timezone.utc):
        return None
    return db.get(User, row.user_id)


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = user_from_request(request, db)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Toca la puerta: inicia sesión para entrar a tu cabaña")
    return user


def current_user_id(user: User = Depends(current_user)) -> int:
    return user.id


# ---------- Freno a la fuerza bruta en el inicio de sesión ----------
class LoginThrottle:
    """Como mucho `limit` intentos fallidos por usuario+IP en `window` segundos."""

    def __init__(self, limit: int = 8, window: float = 600.0) -> None:
        self.limit = limit
        self.window = window
        self._fails: dict[str, deque[float]] = defaultdict(deque)

    def _recent(self, key: str) -> deque[float]:
        bucket = self._fails[key]
        cutoff = time.monotonic() - self.window
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        return bucket

    def blocked(self, key: str) -> bool:
        return len(self._recent(key)) >= self.limit

    def fail(self, key: str) -> None:
        self._recent(key).append(time.monotonic())

    def clear(self, key: str) -> None:
        self._fails.pop(key, None)


# ---------- Cifrado de secretos guardados (contraseñas de aplicación, API keys) ----------
class SecretBox:
    def __init__(self, key: bytes) -> None:
        self._fernet = Fernet(key)

    @classmethod
    def from_settings(cls, secret_key: str | None, data_dir: Path) -> "SecretBox":
        if secret_key:
            return cls(secret_key.encode("ascii"))
        key_file = data_dir / "secret.key"
        if not key_file.exists():
            key_file.write_bytes(Fernet.generate_key())
            try:
                os.chmod(key_file, 0o600)
            except OSError:  # pragma: no cover - Windows ignora permisos POSIX
                pass
        return cls(key_file.read_bytes().strip())

    def encrypt(self, plain: str) -> str:
        return self._fernet.encrypt(plain.encode("utf-8")).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            return self._fernet.decrypt(token.encode("ascii")).decode("utf-8")
        except InvalidToken as exc:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "No se pudo descifrar el secreto guardado: vuelve a ingresarlo") from exc
