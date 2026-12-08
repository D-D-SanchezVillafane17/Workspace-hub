def make(client, **over):
    payload = {"title": "Constelaciones", "body": "Orión y las Pléyades", "tag": "Estrellas", **over}
    res = client.post("/api/notes", json=payload)
    assert res.status_code == 201, res.text
    return res.json()


def test_crud(client):
    note = make(client)
    assert note["tag"] == "estrellas"  # etiquetas en minúsculas
    assert note["paper"] == "rayado" and note["color"] == "musgo"
    assert note["created_at"].endswith("+00:00")
    updated = client.patch(f"/api/notes/{note['id']}", json={"body": "Casiopea", "paper": "cuadriculado"}).json()
    assert updated["body"] == "Casiopea" and updated["paper"] == "cuadriculado"
    assert client.get(f"/api/notes/{note['id']}").json()["title"] == "Constelaciones"
    assert client.delete(f"/api/notes/{note['id']}").status_code == 204
    assert client.get(f"/api/notes/{note['id']}").status_code == 404


def test_validation(client):
    assert client.post("/api/notes", json={"title": ""}).status_code == 422
    assert client.post("/api/notes", json={"title": "x", "color": "neón"}).status_code == 422
    assert client.post("/api/notes", json={"title": "x", "paper": "vidrio"}).status_code == 422


def test_instant_search(client):
    make(client, title="Receta de chocolate", body="Leche y canela", tag="recetas")
    make(client, title="Efecto túnel", body="Barrera de potencial", tag="universidad")
    make(client, title="Descuento 50%", body="literal", tag="otros")
    search = lambda q: sorted(n["title"] for n in client.get("/api/notes", params={"q": q}).json())  # noqa: E731
    assert search("CHOCO") == ["Receta de chocolate"]
    assert search("barrera potencial") == ["Efecto túnel"]   # todas las palabras
    assert search("universidad") == ["Efecto túnel"]          # busca en etiqueta
    assert search("50%") == ["Descuento 50%"]                 # % literal, no comodín
    assert search("%") == ["Descuento 50%"]
    assert search("nada-que-ver") == []


def test_tag_filter_and_tag_counts(client):
    make(client, tag="recetas", color="arcilla")
    make(client, tag="recetas", color="arcilla")
    make(client, tag="salidas")
    assert len(client.get("/api/notes?tag=RECETAS").json()) == 2
    tags = client.get("/api/notes/tags").json()
    assert tags == [{"tag": "recetas", "count": 2, "color": "arcilla"}, {"tag": "salidas", "count": 1, "color": "musgo"}]
