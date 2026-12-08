from datetime import date, timedelta

from app.services.birthdays import birthday_in_year, next_birthday


def test_event_crud(client):
    res = client.post("/api/events", json={"title": "Excursión", "date": "2026-12-09", "kind": "actividad", "time": "07:30"})
    assert res.status_code == 201
    ev = res.json()
    assert client.get(f"/api/events/{ev['id']}").json()["title"] == "Excursión"
    assert len(client.get("/api/events?year=2026&month=12").json()) == 1
    assert client.get("/api/events?year=2026&month=11").json() == []
    patched = client.patch(f"/api/events/{ev['id']}", json={"kind": "examen", "description": "Traer calculadora"}).json()
    assert patched["kind"] == "examen" and patched["description"] == "Traer calculadora"
    assert client.delete(f"/api/events/{ev['id']}").status_code == 204
    assert client.get(f"/api/events/{ev['id']}").status_code == 404


def test_event_validation(client):
    assert client.post("/api/events", json={"title": "x", "date": "2026-13-01"}).status_code == 422
    assert client.post("/api/events", json={"title": "x", "date": "2026-12-01", "kind": "fiesta"}).status_code == 422
    assert client.post("/api/events", json={"title": "x", "date": "2026-12-01", "time": "25:00"}).status_code == 422


def test_calendar_merges_events_and_birthdays(client):
    client.post("/api/events", json={"title": "Fogata", "date": "2026-03-10", "kind": "libre"})
    client.post("/api/people", json={"name": "Valeria", "birthday": "2003-03-14"})
    pins = client.get("/api/calendar?year=2026&month=3").json()
    assert [(p["date"], p["kind"], p["source"]) for p in pins] == [
        ("2026-03-10", "libre", "event"),
        ("2026-03-14", "cumple", "person"),
    ]
    assert pins[1]["emoji"] == "🎂" and "23 años" in pins[1]["description"]
    assert client.get("/api/calendar?year=2026&month=4").json() == []


def test_calendar_validation(client):
    assert client.get("/api/calendar?year=2026&month=13").status_code == 422
    assert client.get("/api/calendar").status_code == 422


def test_upcoming(client):
    soon = date.today() + timedelta(days=3)
    client.post("/api/events", json={"title": "Pronto", "date": soon.isoformat()})
    client.post("/api/events", json={"title": "Lejos", "date": (date.today() + timedelta(days=200)).isoformat()})
    titles = [p["title"] for p in client.get("/api/calendar/upcoming?days=30").json()]
    assert titles == ["Pronto"]


def test_leap_day_birthdays():
    leap = date(2004, 2, 29)
    assert birthday_in_year(leap, 2027) == date(2027, 2, 28)
    assert birthday_in_year(leap, 2028) == date(2028, 2, 29)
    assert next_birthday(date(2000, 1, 1), date(2026, 12, 7)) == date(2027, 1, 1)
    assert next_birthday(date(2000, 12, 7), date(2026, 12, 7)) == date(2026, 12, 7)
