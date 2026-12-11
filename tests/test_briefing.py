"""Resumen de hoy en Inicio y sincronización de cumpleaños del directorio con el calendario."""
from datetime import date, timedelta

from tests.test_mail_ai import FakeIMAP, connect

DAY = date(2026, 12, 9)  # miércoles


def test_briefing_without_mailbox(client):
    client.post("/api/schedule", json={"title": "Cálculo II", "day_of_week": 2, "start_time": "10:00", "end_time": "11:40"})
    client.post("/api/schedule", json={"title": "Química", "day_of_week": 2, "start_time": "08:00", "end_time": "09:40"})
    client.post("/api/schedule", json={"title": "Otro día", "day_of_week": 3, "start_time": "08:00", "end_time": "09:40"})
    client.post("/api/events", json={"title": "Entrega", "date": DAY.isoformat(), "kind": "examen"})
    client.post("/api/events", json={"title": "Mañana", "date": (DAY + timedelta(days=1)).isoformat()})
    client.post("/api/people", json={"name": "Valeria", "birthday": "2004-12-12"})
    client.post("/api/people", json={"name": "Lejos", "birthday": "2004-01-30"})
    b = client.get("/api/briefing", params={"day": DAY.isoformat()}).json()
    assert b["weekday"] == 2
    assert [c["title"] for c in b["classes"]] == ["Química", "Cálculo II"]
    assert [p["title"] for p in b["today_pins"]] == ["Entrega"]
    assert [(p["title"], p["days_until"]) for p in b["birthdays"]] == [("Cumpleaños de Valeria", 3)]
    assert b["mail"] == {"connected": False, "ok": True, "unread": 0, "university_unread": 0,
                         "important_unread": 0, "error": None}


def test_briefing_counts_unread_mail(client):
    client.app.state.imap_factory = FakeIMAP
    connect(client)
    mail = client.get("/api/briefing").json()["mail"]
    assert mail["connected"] and mail["ok"] and mail["unread"] == 3
    assert mail["university_unread"] >= 1 and mail["important_unread"] >= 1


def test_briefing_survives_broken_mailbox(client):
    client.app.state.imap_factory = FakeIMAP
    connect(client)

    class Down(FakeIMAP):
        def login(self, user, password):
            raise OSError("sin red")

    client.app.state.imap_factory = Down
    res = client.get("/api/briefing")
    assert res.status_code == 200 and res.json()["mail"]["ok"] is False


def test_birthday_pin_follows_contact(client):
    pid = client.post("/api/people", json={"name": "Ana", "birthday": "2000-05-20"}).json()["id"]
    titles = lambda y, m: [p["title"] for p in client.get(f"/api/calendar?year={y}&month={m}").json()]
    assert titles(2026, 5) == titles(2031, 5) == ["Cumpleaños de Ana"]  # todos los años
    client.patch(f"/api/people/{pid}", json={"name": "Ana Lucía", "birthday": "2000-06-02"})
    assert titles(2026, 5) == [] and titles(2026, 6) == ["Cumpleaños de Ana Lucía"]
    client.patch(f"/api/people/{pid}", json={"birthday": None})
    assert titles(2026, 6) == []
    client.patch(f"/api/people/{pid}", json={"birthday": "2000-06-02"})
    client.delete(f"/api/people/{pid}")
    assert titles(2026, 6) == []


def test_birthday_no_duplicates_with_manual_event(client):
    client.post("/api/people", json={"name": "Ana", "birthday": "2000-05-20"})
    client.post("/api/events", json={"title": "🎂 Cumpleaños de Ana", "date": "2026-05-20", "kind": "cumple"})
    pins = client.get("/api/calendar?year=2026&month=5").json()
    assert len(pins) == 1 and pins[0]["source"] == "person"


def test_pins_report_days_until(client):
    soon = date.today() + timedelta(days=2)
    client.post("/api/people", json={"name": "Pronto", "birthday": soon.replace(year=2001).isoformat()})
    pins = client.get("/api/calendar/upcoming?days=7").json()
    assert pins[0]["days_until"] == 2
