"""Cabañas multiusuario: registro, sesión segura y aislamiento total de datos."""
from datetime import date

from app.models import User
from tests.conftest import PASSWORD, PNG_1PX, camper, register


def test_register_sets_httponly_session_cookie(anon):
    res = anon.post("/api/auth/register", json={"username": "Denzhel", "password": PASSWORD})
    assert res.status_code == 201
    assert res.json()["username"] == "denzhel"
    cookie = res.headers["set-cookie"].lower()
    assert "camp_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert anon.get("/api/auth/me").json()["username"] == "denzhel"


def test_password_is_hashed_with_bcrypt(client):
    with client.app.state.session_factory() as db:
        user = db.query(User).one()
    assert user.password_hash.startswith("$2") and PASSWORD not in user.password_hash


def test_api_requires_login(anon):
    for path in ["/api/schedule", "/api/events", "/api/notes", "/api/people", "/api/calendar/upcoming",
                 "/api/auth/me", "/api/mail", "/api/ai", "/api/friends"]:
        assert anon.get(path).status_code == 401, path
    assert anon.post("/api/notes", json={"title": "x"}).status_code == 401


def test_register_validation_and_duplicates(anon):
    assert anon.post("/api/auth/register", json={"username": "ab", "password": PASSWORD}).status_code == 422
    assert anon.post("/api/auth/register", json={"username": "ok_name", "password": "corta"}).status_code == 422
    assert anon.post("/api/auth/register", json={"username": "mal nombre", "password": PASSWORD}).status_code == 422
    assert anon.post("/api/auth/register", json={"username": "x" * 5, "password": "ñ" * 40}).status_code == 422
    register(anon, "lucia")
    res = anon.post("/api/auth/register", json={"username": "LUCIA", "password": PASSWORD})
    assert res.status_code == 409


def test_login_logout_cycle(anon):
    register(anon, "denzhel")
    assert anon.post("/api/auth/logout").status_code == 204
    assert anon.get("/api/auth/me").status_code == 401
    assert anon.post("/api/auth/login", json={"username": "denzhel", "password": "otra-cosa"}).status_code == 401
    assert anon.post("/api/auth/login", json={"username": "nadie", "password": PASSWORD}).status_code == 401
    res = anon.post("/api/auth/login", json={"username": " Denzhel ", "password": PASSWORD})
    assert res.status_code == 200 and "httponly" in res.headers["set-cookie"].lower()
    assert anon.get("/api/auth/me").status_code == 200


def test_logout_invalidates_the_token_server_side(anon):
    register(anon, "denzhel")
    token = anon.cookies.get("camp_session")
    anon.post("/api/auth/logout")
    anon.cookies.set("camp_session", token)
    assert anon.get("/api/auth/me").status_code == 401


def test_forged_cookie_is_rejected(anon):
    anon.cookies.set("camp_session", "inventado")
    assert anon.get("/api/notes").status_code == 401


def test_login_is_throttled_after_repeated_failures(anon):
    register(anon, "denzhel")
    for _ in range(8):
        anon.post("/api/auth/login", json={"username": "denzhel", "password": "nop-nop-nop"})
    res = anon.post("/api/auth/login", json={"username": "denzhel", "password": PASSWORD})
    assert res.status_code == 429


def test_cross_origin_writes_are_blocked(client):
    res = client.post("/api/notes", json={"title": "x"}, headers={"Origin": "https://malvado.example"})
    assert res.status_code == 403
    ok = client.post("/api/notes", json={"title": "x"}, headers={"Origin": "http://testserver"})
    assert ok.status_code == 201


def test_each_cabin_is_private(client):
    amiga = camper(client.app, "amiga")
    note = client.post("/api/notes", json={"title": "Mi diario", "body": "secreto"}).json()
    postit = client.post("/api/schedule", json={"title": "Cálculo", "day_of_week": 0,
                                                "start_time": "08:00", "end_time": "09:00"}).json()
    event = client.post("/api/events", json={"title": "Examen", "date": date.today().isoformat(),
                                             "kind": "examen"}).json()
    person = client.post("/api/people", json={"name": "Vale", "birthday": "2003-01-02"}).json()

    # La amiga no ve nada en sus listados…
    assert amiga.get("/api/notes").json() == []
    assert amiga.get("/api/notes?q=secreto").json() == []
    assert amiga.get("/api/notes/tags").json() == []
    assert amiga.get("/api/schedule").json() == []
    assert amiga.get("/api/events").json() == []
    assert amiga.get("/api/people").json() == []
    assert amiga.get("/api/calendar/upcoming?days=366").json() == []
    # …ni puede tocar las filas ajenas aunque adivine el id.
    for path in [f"/api/notes/{note['id']}", f"/api/schedule/{postit['id']}",
                 f"/api/events/{event['id']}", f"/api/people/{person['id']}"]:
        assert amiga.get(path).status_code == 404, path
        assert amiga.patch(path, json={"title": "hackeado", "name": "hackeado"}).status_code == 404, path
        assert amiga.delete(path).status_code == 404, path
    assert amiga.post(f"/api/schedule/{postit['id']}/send-to-back").status_code == 404
    assert client.get(f"/api/notes/{note['id']}").json()["title"] == "Mi diario"


def test_photos_are_only_served_to_their_owner(client, anon):
    person = client.post("/api/people", json={"name": "Vale"}).json()
    url = client.post(f"/api/people/{person['id']}/photo",
                      files={"photo": ("cara.png", PNG_1PX, "image/png")}).json()["photo_url"]
    assert client.get(url).content == PNG_1PX
    amiga = camper(client.app, "amiga")
    assert amiga.get(url).status_code == 404
    client.post("/api/auth/logout")
    assert client.get(url).status_code == 401
    assert client.get("/uploads/..%2Fsecret.key").status_code in (401, 404)


def test_new_cabins_arrive_furnished_when_seeding(seeded_client):
    assert len(seeded_client.get("/api/notes").json()) >= 5
    amiga = camper(seeded_client.app, "amiga")
    assert len(amiga.get("/api/notes").json()) >= 5
    # Las notas sembradas de cada una son filas distintas
    mine = {n["id"] for n in seeded_client.get("/api/notes").json()}
    hers = {n["id"] for n in amiga.get("/api/notes").json()}
    assert mine.isdisjoint(hers)


def test_first_cabin_inherits_phase1_rows(anon):
    from app.models import Note

    with anon.app.state.session_factory() as db:
        db.add(Note(title="Nota de la Fase 1", body="sin dueño"))
        db.commit()
    register(anon, "denzhel")
    assert [n["title"] for n in anon.get("/api/notes").json()] == ["Nota de la Fase 1"]
    amiga = camper(anon.app, "amiga")
    assert amiga.get("/api/notes").json() == []


def test_upgrade_adds_user_id_to_phase1_database(tmp_path):
    import sqlite3

    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import _settings

    settings = _settings(tmp_path, seed=False)
    settings.data_dir.mkdir(parents=True)
    con = sqlite3.connect(settings.data_dir / "camp.db")
    con.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, title VARCHAR(160), body TEXT, tag VARCHAR(40),"
                " color VARCHAR(20), paper VARCHAR(20), created_at DATETIME, updated_at DATETIME)")
    con.execute("INSERT INTO notes (title, body, tag, color, paper, created_at, updated_at)"
                " VALUES ('Vieja', 'hoja', 'general', 'musgo', 'rayado', '2026-01-01', '2026-01-01')")
    con.commit()
    con.close()
    with TestClient(create_app(settings)) as c:
        register(c, "denzhel")
        assert [n["title"] for n in c.get("/api/notes").json()] == ["Vieja"]
