def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_frontend_is_served_with_security_headers(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "Campamento Base" in res.text
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in res.headers["content-security-policy"]


def test_static_assets(client):
    for path in ["/css/textures.css", "/css/cabana.css", "/css/components.css", "/js/app.js",
                 "/img/textures/wood.svg", "/img/textures/cork.svg", "/img/textures/paper.svg"]:
        assert client.get(path).status_code == 200, path


def test_seed_fills_the_cabin_once(seeded_client):
    assert len(seeded_client.get("/api/schedule").json()) >= 10
    assert len(seeded_client.get("/api/notes").json()) >= 5
    assert len(seeded_client.get("/api/people").json()) >= 4
    assert len(seeded_client.get("/api/calendar/upcoming?days=60").json()) >= 5


def test_seed_is_idempotent(seeded_client):
    from app.seed import seed_database

    factory = seeded_client.app.state.session_factory
    with factory() as db:
        assert seed_database(db) is False


def test_landscapes_and_pixel_art_are_served(client):
    for path in ["/fondos/Paisaje1.jpg", "/fondos/Paisaje2.jpg", "/fondos/Paisaje3.jpg",
                 "/fondos/Paisaje4.webp", "/fondos/Paisaje5.jpg", "/fondos/pixelARTlibro.gif",
                 "/img/pixel/farol.svg", "/img/pixel/libro.svg", "/img/textures/carton.svg",
                 "/css/pixel.css", "/js/ambience.js"]:
        assert client.get(path).status_code == 200, path


def test_header_has_scenery_and_day_night_controls(client):
    html = client.get("/").text
    assert 'id="theme-toggle"' in html and 'id="scenery"' in html and 'id="critters"' in html
