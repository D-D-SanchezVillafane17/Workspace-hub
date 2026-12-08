from datetime import date, timedelta

from tests.conftest import PNG_1PX


def make(client, **over):
    res = client.post("/api/people", json={"name": "Mateo Rivas", "emblem": "🔭", **over})
    assert res.status_code == 201, res.text
    return res.json()


def test_crud_and_birthday_fields(client):
    soon = date.today() + timedelta(days=10)
    person = make(client, birthday=date(2002, soon.month, min(soon.day, 28)).isoformat(), likes="Ajedrez")
    assert person["days_until_birthday"] is not None and person["days_until_birthday"] <= 10
    assert person["turning_age"] in (soon.year - 2002, soon.year - 2002 + 1)
    assert person["photo_url"] is None
    updated = client.patch(f"/api/people/{person['id']}", json={"nickname": "Teo", "birthday": None}).json()
    assert updated["nickname"] == "Teo" and updated["birthday"] is None and updated["days_until_birthday"] is None
    assert client.get(f"/api/people/{person['id']}").json()["likes"] == "Ajedrez"
    assert client.delete(f"/api/people/{person['id']}").status_code == 204
    assert client.get(f"/api/people/{person['id']}").status_code == 404


def test_list_sorted_by_next_birthday(client):
    today = date.today()
    far = today + timedelta(days=200)
    near = today + timedelta(days=2)
    make(client, name="Lejana", birthday=date(2000, far.month, min(far.day, 28)).isoformat())
    make(client, name="Cercana", birthday=date(2000, near.month, min(near.day, 28)).isoformat())
    make(client, name="Sin fecha")
    assert [p["name"] for p in client.get("/api/people").json()] == ["Cercana", "Lejana", "Sin fecha"]


def test_validation(client):
    assert client.post("/api/people", json={"name": ""}).status_code == 422
    assert client.post("/api/people", json={"name": "x", "birthday": "no-es-fecha"}).status_code == 422


def test_photo_upload_replace_and_delete(client):
    person = make(client)
    upload_dir = client.app.state.settings.upload_dir
    res = client.post(f"/api/people/{person['id']}/photo", files={"photo": ("cara.png", PNG_1PX, "image/png")})
    assert res.status_code == 200, res.text
    url = res.json()["photo_url"]
    assert url.startswith("/uploads/") and url.endswith(".png")
    served = client.get(url)
    assert served.status_code == 200 and served.content == PNG_1PX
    first_file = upload_dir / url.rsplit("/", 1)[1]
    assert first_file.exists()

    # reemplazar borra la foto anterior
    url2 = client.post(f"/api/people/{person['id']}/photo", files={"photo": ("otra.png", PNG_1PX, "image/png")}).json()["photo_url"]
    assert url2 != url and not first_file.exists()

    res = client.delete(f"/api/people/{person['id']}/photo")
    assert res.json()["photo_url"] is None
    assert not (upload_dir / url2.rsplit("/", 1)[1]).exists()


def test_photo_rejects_non_images_even_with_image_content_type(client):
    person = make(client)
    res = client.post(f"/api/people/{person['id']}/photo",
                      files={"photo": ("x.png", b"<script>alert(1)</script>", "image/png")})
    assert res.status_code == 415


def test_photo_rejects_too_large(client):
    person = make(client)
    big = PNG_1PX + b"\0" * (client.app.state.settings.max_upload_bytes + 1)
    res = client.post(f"/api/people/{person['id']}/photo", files={"photo": ("big.png", big, "image/png")})
    assert res.status_code == 413


def test_deleting_person_removes_photo(client):
    person = make(client)
    url = client.post(f"/api/people/{person['id']}/photo", files={"photo": ("c.png", PNG_1PX, "image/png")}).json()["photo_url"]
    client.delete(f"/api/people/{person['id']}")
    assert not (client.app.state.settings.upload_dir / url.rsplit("/", 1)[1]).exists()


def test_photo_404(client):
    assert client.post("/api/people/999/photo", files={"photo": ("c.png", PNG_1PX, "image/png")}).status_code == 404
