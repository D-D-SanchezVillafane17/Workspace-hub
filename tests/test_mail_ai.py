"""Mi Correo (IMAP con contraseña cifrada) y Mi IA (local y con API key propia)."""
import imaplib
import json

import httpx
import pytest

from app.models import AIProfile, MailAccount
from tests.conftest import camper

APP_PASSWORD = "abcd efgh ijkl mnop"


def _header(sender: str, subject: str, date: str, extra: str = "") -> bytes:
    return f"From: {sender}\r\nSubject: {subject}\r\nDate: {date}\r\n{extra}\r\n".encode()


MAILBOX = [
    (b"1 (UID 101 FLAGS (\\Seen))", _header("Profe Ramos <ramos@uni.edu.pe>", "Notas del parcial", "Mon, 7 Dec 2026 09:00:00 -0500")),
    (b"2 (UID 102 FLAGS ())", _header("Tienda <ofertas@tienda.com>", "=?utf-8?q?Descuentos_de_diciembre?=", "Mon, 7 Dec 2026 10:00:00 -0500")),
    (b"3 (UID 103 FLAGS (\\Flagged))", _header("Mamá <mama@correo.com>", "Llamar al dentista", "Sun, 6 Dec 2026 18:00:00 -0500")),
    (b"4 (UID 104 FLAGS ())", _header("Secretaría <sec@correo.com>", "URGENTE: matrícula del curso", "Tue, 8 Dec 2026 08:00:00 -0500")),
]


class FakeIMAP:
    """Servidor IMAP mínimo en memoria."""

    calls: list = []

    def __init__(self, host, port):
        FakeIMAP.calls.append(("connect", host, port))

    def login(self, user, password):
        FakeIMAP.calls.append(("login", user, password))
        if password != APP_PASSWORD.replace(" ", ""):
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")
        return "OK", [b"ok"]

    def select(self, box, readonly=False):
        assert readonly is True  # nunca modificamos el buzón
        return "OK", [b"4"]

    def uid(self, command, *args):
        if command == "search":
            return "OK", [b"101 102 103 104"]
        assert "BODY.PEEK" in args[-1]  # no marca como leído
        out = []
        for meta, header in MAILBOX:
            out += [(meta, header), b")"]
        return "OK", out

    def logout(self):
        return "BYE", []


@pytest.fixture
def fake_imap(client):
    FakeIMAP.calls = []
    client.app.state.imap_factory = FakeIMAP
    return FakeIMAP


def connect(client, password=APP_PASSWORD):
    return client.put("/api/mail", json={"provider": "gmail", "email": "denzhel@gmail.com", "app_password": password})


def test_mail_connect_encrypts_password(client, fake_imap):
    assert client.get("/api/mail").json() == {"connected": False, "provider": None, "email": None, "keywords": ""}
    res = connect(client)
    assert res.status_code == 200 and res.json()["connected"] is True
    assert "app_password" not in res.text and "abcd" not in res.text
    assert ("connect", "imap.gmail.com", 993) in fake_imap.calls
    with client.app.state.session_factory() as db:
        stored = db.query(MailAccount).one().secret
    assert "abcdefghijklmnop" not in stored
    assert client.app.state.secret_box.decrypt(stored) == "abcdefghijklmnop"


def test_mail_rejects_bad_credentials_without_saving(client, fake_imap):
    res = connect(client, password="equivocada")
    assert res.status_code == 400
    assert client.get("/api/mail").json()["connected"] is False


def test_mail_only_known_providers(client, fake_imap):
    res = client.put("/api/mail", json={"provider": "evil", "email": "a@b.co", "app_password": "x" * 10})
    assert res.status_code == 422


def test_inbox_and_quick_filters(client, fake_imap):
    assert client.get("/api/mail/inbox").status_code == 404
    connect(client)
    inbox = client.get("/api/mail/inbox").json()
    assert inbox["total"] == 4
    assert [m["uid"] for m in inbox["messages"]] == ["104", "102", "101", "103"]  # más reciente primero
    assert inbox["messages"][1]["subject"] == "Descuentos de diciembre"  # cabecera MIME decodificada

    def uids(name):
        return {m["uid"] for m in client.get(f"/api/mail/inbox?filter={name}").json()["messages"]}

    assert uids("universidad") == {"101", "104"}  # dominio .edu y palabra clave
    assert uids("importantes") == {"103", "104"}  # \\Flagged y URGENTE
    assert uids("no_leidos") == {"102", "103", "104"}
    assert client.get("/api/mail/inbox?filter=spam").status_code == 422


def test_mailbox_is_per_cabin(client, fake_imap):
    connect(client)
    amiga = camper(client.app, "amiga")
    assert amiga.get("/api/mail").json()["connected"] is False
    assert amiga.get("/api/mail/inbox").status_code == 404
    assert client.delete("/api/mail").status_code == 204
    assert client.get("/api/mail").json()["connected"] is False


# ---------------------------------------------------------------- Mi IA
def test_ai_defaults_to_local_mode(client):
    assert client.get("/api/ai").json() == {"provider": "local", "model": "estudio-local", "has_key": False, "key_hint": ""}


def test_local_summary_of_notes(client):
    client.post("/api/notes", json={"title": "Efecto túnel", "tag": "fisica",
                                    "body": "Una partícula atraviesa una barrera de potencial. La probabilidad cae "
                                            "exponencialmente con el ancho de la barrera. Se usa en el microscopio "
                                            "de efecto túnel. También explica la fusión en el Sol."})
    client.post("/api/notes", json={"title": "Receta de chocolate", "tag": "recetas", "body": "Leche y cacao."})
    res = client.post("/api/ai/ask", json={"mode": "resumir", "tag": "fisica"})
    assert res.status_code == 200
    data = res.json()
    assert data["provider"] == "local" and data["sources"] == ["Efecto túnel"]
    assert "Efecto túnel" in data["answer"] and "Preguntas de repaso" in data["answer"]
    assert "chocolate" not in data["answer"]


def test_local_explain_uses_my_notes_and_facts(client):
    client.post("/api/notes", json={"title": "Apuntes de óptica", "body": "La refracción cambia la dirección de la luz."})
    data = client.post("/api/ai/ask", json={"mode": "explicar", "prompt": "refracción de la luz"}).json()
    assert data["sources"] == ["Apuntes de óptica"]
    assert "Feynman" in data["answer"]
    assert client.post("/api/ai/ask", json={"mode": "explicar", "prompt": ""}).status_code == 422


def test_local_help_mentions_upcoming_exams(client):
    from datetime import date, timedelta

    client.post("/api/events", json={"title": "Parcial de Cálculo", "kind": "examen",
                                     "date": (date.today() + timedelta(days=3)).isoformat()})
    data = client.post("/api/ai/ask", json={"mode": "ayuda", "prompt": "organizar mi semana"}).json()
    assert "Parcial de Cálculo" in data["answer"] and "en 3 día(s)" in data["answer"]


def test_ai_key_is_encrypted_and_never_returned(client):
    res = client.put("/api/ai", json={"provider": "anthropic", "api_key": "sk-ant-secreta-1234"})
    assert res.status_code == 200
    assert res.json() == {"provider": "anthropic", "model": "claude-opus-5-5", "has_key": True, "key_hint": "…1234"}
    with client.app.state.session_factory() as db:
        assert "secreta" not in db.query(AIProfile).one().secret
    # Cambiar de proveedor exige una key nueva; volver a local la borra
    assert client.put("/api/ai", json={"provider": "openai"}).status_code == 422
    assert client.put("/api/ai", json={"provider": "local"}).json()["has_key"] is False
    assert client.put("/api/ai", json={"provider": "gemini", "model": "../../x", "api_key": "k"}).status_code == 422


def _mock(handler):
    return httpx.MockTransport(handler)


def test_anthropic_request_shape(client):
    client.post("/api/notes", json={"title": "Normalización", "tag": "bd", "body": "Hasta 3FN: sin dependencias transitivas."})
    client.put("/api/ai", json={"provider": "anthropic", "api_key": "sk-ant-secreta-1234"})
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "La 3FN evita…"}],
            "stop_reason": "end_turn",
        })

    client.app.state.ai_transport = _mock(handler)
    data = client.post("/api/ai/ask", json={"mode": "resumir", "tag": "bd"}).json()
    assert data == {"provider": "anthropic", "model": "claude-opus-5-5", "answer": "La 3FN evita…", "sources": ["Normalización"]}
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["headers"]["x-api-key"] == "sk-ant-secreta-1234"
    assert seen["headers"]["anthropic-version"] == "2023-06-01"
    assert seen["body"]["model"] == "claude-opus-5-5"
    assert "Hasta 3FN" in seen["body"]["messages"][0]["content"]


def test_anthropic_refusal_and_bad_key(client):
    client.put("/api/ai", json={"provider": "anthropic", "api_key": "sk-ant-secreta-1234"})
    client.app.state.ai_transport = _mock(lambda r: httpx.Response(200, json={"content": [], "stop_reason": "refusal"}))
    assert client.post("/api/ai/ask", json={"mode": "explicar", "prompt": "x"}).status_code == 502
    client.app.state.ai_transport = _mock(lambda r: httpx.Response(401, json={"error": {}}))
    res = client.post("/api/ai/ask", json={"mode": "explicar", "prompt": "x"})
    assert res.status_code == 502 and "API key" in res.json()["detail"]


def test_openai_and_gemini_request_shapes(client):
    seen = []

    def handler(request: httpx.Request):
        seen.append(request)
        if "openai" in request.url.host:
            return httpx.Response(200, json={"choices": [{"message": {"content": "Hola desde OpenAI"}}]})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Hola desde Gemini"}]}}]})

    client.app.state.ai_transport = _mock(handler)
    client.put("/api/ai", json={"provider": "openai", "api_key": "sk-openai-9999", "model": "gpt-4.1-mini"})
    assert client.post("/api/ai/ask", json={"mode": "ayuda", "prompt": "hola"}).json()["answer"] == "Hola desde OpenAI"
    assert seen[-1].headers["authorization"] == "Bearer sk-openai-9999"
    client.put("/api/ai", json={"provider": "gemini", "api_key": "gem-key-7777"})
    assert client.post("/api/ai/ask", json={"mode": "ayuda", "prompt": "hola"}).json()["answer"] == "Hola desde Gemini"
    assert seen[-1].url.path == "/v1beta/models/gemini-2.5-flash:generateContent"
    assert seen[-1].headers["x-goog-api-key"] == "gem-key-7777"


def test_ai_profile_is_per_cabin(client):
    client.put("/api/ai", json={"provider": "anthropic", "api_key": "sk-ant-secreta-1234"})
    amiga = camper(client.app, "amiga")
    assert amiga.get("/api/ai").json()["provider"] == "local"


def test_mail_password_with_nbsp_and_real_imap_detail(client, fake_imap):
    res = connect(client, password="abcd efgh ijkl\tmnop")
    assert res.status_code == 200, res.text
    assert any(c[0] == "login" and c[2] == "abcdefghijklmnop" for c in fake_imap.calls)
    bad = connect(client, password="equivocada")
    assert bad.status_code == 400 and "AUTHENTICATIONFAILED" in bad.json()["detail"]
