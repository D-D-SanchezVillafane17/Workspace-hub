"""Buzón IMAP de solo lectura: cabeceras de los últimos mensajes y filtros rápidos.

Solo se habla con los servidores de Gmail y Outlook (nunca con un host que
escriba el usuario), por SSL, y sin marcar nada como leído (BODY.PEEK).
"""
from __future__ import annotations

import email
import imaplib
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime
from typing import Any

IMAP_HOSTS: dict[str, tuple[str, int]] = {
    "gmail": ("imap.gmail.com", 993),
    "outlook": ("outlook.office365.com", 993),
}

IMPORTANT_WORDS = ("urgente", "importante", "important", "urgent", "plazo", "deadline", "recordatorio")

ImapFactory = Callable[[str, int], Any]


def default_imap_factory(host: str, port: int) -> imaplib.IMAP4_SSL:
    return imaplib.IMAP4_SSL(host, port, timeout=20)


class MailError(Exception):
    """Fallo al hablar con el servidor de correo (mensaje apto para el usuario)."""


def clean_password(password: str) -> str:
    """Google muestra la clave en bloques ("abcd efgh …"), a veces con espacios no separables."""
    return "".join(password.split())


def _detail(exc: BaseException) -> str:
    raw = exc.args[0] if exc.args else exc
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
    return text.strip()[:240]


_HINTS = (
    ("application-specific password", "Gmail exige una contraseña de aplicación (requiere verificación en 2 pasos)."),
    ("web browser", "Google bloqueó el acceso: entra a tu cuenta desde el navegador y vuelve a intentarlo."),
    ("web login", "Google bloqueó el acceso: entra a tu cuenta desde el navegador y vuelve a intentarlo."),
    ("invalid credentials", "Correo o contraseña de aplicación incorrectos, o IMAP desactivado en la cuenta."),
    ("authenticationfailed", "Correo o contraseña de aplicación incorrectos, o IMAP desactivado en la cuenta."),
    ("basicauthblocked", "Outlook tiene bloqueado el acceso IMAP con contraseña para esta cuenta."),
)


def _login(conn: Any, user: str, password: str) -> None:
    try:
        conn.login(user.strip(), clean_password(password))
    except imaplib.IMAP4.error as exc:
        detail = _detail(exc)
        hint = next((h for key, h in _HINTS if key in detail.lower()), "El servidor rechazó el correo o la contraseña de aplicación.")
        raise MailError(f"{hint} Respuesta del servidor: {detail}" if detail else hint) from exc


def _connect(factory: ImapFactory, provider: str) -> Any:
    host, port = IMAP_HOSTS[provider]
    try:
        return factory(host, port)
    except (OSError, imaplib.IMAP4.error) as exc:
        raise MailError(f"No se pudo conectar con {host}:{port} ({_detail(exc) or type(exc).__name__})") from exc


@dataclass(slots=True)
class Envelope:
    uid: str
    sender: str
    sender_email: str
    subject: str
    date: datetime | None
    unread: bool
    important: bool
    university: bool


def _decode(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        return str(make_header(decode_header(raw))).strip()
    except (UnicodeDecodeError, LookupError, ValueError):
        return raw.strip()


def parse_keywords(raw: str) -> list[str]:
    return [k.strip().lower() for k in raw.split(",") if k.strip()]


_FETCH_RE = re.compile(rb"UID (\d+)")
_FLAGS_RE = re.compile(rb"FLAGS \(([^)]*)\)")


def _parse_fetch(data: list[Any], keywords: list[str]) -> list[Envelope]:
    out: list[Envelope] = []
    for part in data:
        if not isinstance(part, tuple) or len(part) < 2:
            continue
        meta, header_bytes = part[0], part[1]
        uid_match = _FETCH_RE.search(meta)
        flags_match = _FLAGS_RE.search(meta)
        flags = flags_match.group(1).decode("ascii", "replace").lower() if flags_match else ""
        msg = email.message_from_bytes(header_bytes)
        name, address = parseaddr(_decode(msg.get("From")))
        subject = _decode(msg.get("Subject")) or "(sin asunto)"
        try:
            when = parsedate_to_datetime(msg.get("Date")) if msg.get("Date") else None
        except (TypeError, ValueError):
            when = None
        if when is not None and when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        haystack = f"{subject} {name} {address}".lower()
        domain = address.rsplit("@", 1)[-1].lower() if "@" in address else ""
        university = (
            ".edu" in domain
            or any(k in haystack for k in keywords)
        )
        important = (
            "\\flagged" in flags
            or msg.get("Importance", "").lower() == "high"
            or msg.get("X-Priority", "").strip().startswith(("1", "2"))
            or any(w in subject.lower() for w in IMPORTANT_WORDS)
        )
        out.append(Envelope(
            uid=uid_match.group(1).decode() if uid_match else "",
            sender=name or address,
            sender_email=address,
            subject=subject,
            date=when,
            unread="\\seen" not in flags,
            important=important,
            university=university,
        ))
    return out


def check_login(factory: ImapFactory, provider: str, user: str, password: str) -> None:
    conn = _connect(factory, provider)
    try:
        _login(conn, user, password)
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001 - cerrar sin importar el estado
            pass


def fetch_inbox(
    factory: ImapFactory, provider: str, user: str, password: str, keywords: list[str], limit: int = 40
) -> list[Envelope]:
    conn = _connect(factory, provider)
    try:
        _login(conn, user, password)
        status, _ = conn.select("INBOX", readonly=True)
        if status != "OK":
            raise MailError("No se pudo abrir la bandeja de entrada")
        status, data = conn.uid("search", None, "ALL")
        if status != "OK":
            raise MailError("No se pudo leer la bandeja de entrada")
        uids = data[0].split()[-limit:] if data and data[0] else []
        if not uids:
            return []
        status, fetched = conn.uid(
            "fetch", b",".join(uids).decode(),
            "(UID FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE IMPORTANCE X-PRIORITY)])",
        )
        if status != "OK":
            raise MailError("No se pudieron leer los mensajes")
        envelopes = _parse_fetch(fetched, keywords)
    except (OSError, imaplib.IMAP4.error) as exc:
        raise MailError(f"Se cortó la conexión con el servidor de correo ({_detail(exc) or type(exc).__name__})") from exc
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass
    envelopes.sort(key=lambda e: e.date.timestamp() if e.date else 0.0, reverse=True)
    return envelopes


def apply_filter(envelopes: list[Envelope], name: str) -> list[Envelope]:
    if name == "universidad":
        return [e for e in envelopes if e.university]
    if name == "importantes":
        return [e for e in envelopes if e.important]
    if name == "no_leidos":
        return [e for e in envelopes if e.unread]
    return envelopes
