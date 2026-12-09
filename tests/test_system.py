def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_frontend_is_served_with_security_headers(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "Hub" in res.text and "/css/app.css" in res.text
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in res.headers["content-security-policy"]


def test_static_assets(client):
    for path in ["/css/app.css", "/js/app.js", "/js/theme.js", "/js/ui.js", "/js/md.js", "/img/favicon.svg"]:
        assert client.get(path).status_code == 200, path


def test_seed_fills_the_cabin_once(seeded_client):
    assert len(seeded_client.get("/api/schedule").json()) >= 10
    assert len(seeded_client.get("/api/notes").json()) >= 5
    assert len(seeded_client.get("/api/people").json()) >= 4
    assert len(seeded_client.get("/api/calendar/upcoming?days=60").json()) >= 5


def test_seed_is_idempotent(seeded_client):
    from app.seed import seed_database

    factory = seeded_client.app.state.session_factory
    me = seeded_client.get("/api/auth/me").json()
    with factory() as db:
        assert seed_database(db, me["id"]) is False


def test_workspace_modules_are_served_and_old_theme_is_gone(client):
    for path in ["/js/home.js", "/js/notes.js", "/js/calendar.js", "/js/schedule.js", "/js/news.js",
                 "/js/people.js", "/js/mail.js"]:
        assert client.get(path).status_code == 200, path
    for path in ["/css/textures.css", "/css/pixel.css", "/js/ambience.js", "/js/wisdom.js", "/fondos/Paisaje1.jpg"]:
        assert client.get(path).status_code == 404, path


def test_header_has_light_dark_switch_and_sidebar(client):
    html = client.get("/").text
    assert 'id="theme-toggle"' in html and 'role="switch"' in html
    for route in ["inicio", "notas", "calendario", "horario", "chat", "noticias", "personas", "correo", "ajustes"]:
        assert f'href="#{route}"' in html, route


def test_phase2_assets_are_served(anon):
    for path in ["/js/auth.js", "/js/settings.js", "/js/chat.js"]:
        assert anon.get(path).status_code == 200, path
    for path in ["/js/campfire.js", "/css/fogata.css", "/img/pixel/fogata.svg"]:
        assert anon.get(path).status_code == 404, path


def test_page_has_login_shell_and_views(anon):
    html = anon.get("/").text
    for marker in ['id="auth"', 'id="auth-form"', 'id="view-ajustes"', 'id="view-chat"', 'id="view-correo"',
                   'id="view-notas"', 'id="view-horario"', 'id="chat-badge"', 'id="modal"']:
        assert marker in html, marker
    assert "fogata" not in html.lower()
