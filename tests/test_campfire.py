"""Fogata: amigos, chat por polling y archivos/apuntes compartidos."""
from tests.conftest import PNG_1PX, camper

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def friends(a, b):
    """Hace amigos a dos campistas y devuelve el id de b visto por a."""
    b_me = b.get("/api/auth/me").json()
    a_me = a.get("/api/auth/me").json()
    assert a.post("/api/friends", json={"username": b_me["username"]}).status_code == 201
    assert b.post(f"/api/friends/{a_me['id']}/accept").status_code == 200
    return b_me["id"], a_me["id"]


def test_search_and_friend_request_flow(client):
    lucia = camper(client.app, "lucia", "Lucía Fernández")
    camper(client.app, "mateo")
    found = client.get("/api/campers?q=luc").json()
    assert [c["username"] for c in found] == ["lucia"] and found[0]["relation"] == "ninguna"
    assert client.get("/api/campers?q=fernández").json()[0]["username"] == "lucia"  # por nombre visible
    assert client.get("/api/campers?q=denz").json() == []  # nunca a uno mismo
    assert client.get("/api/campers", params={"q": "%_"}).json() == []  # comodines escapados
    assert client.get("/api/campers?q=a").status_code == 422

    res = client.post("/api/friends", json={"username": "@Lucia"})
    assert res.status_code == 201 and res.json()["relation"] == "enviada"
    assert client.post("/api/friends", json={"username": "lucia"}).status_code == 409
    assert client.post("/api/friends", json={"username": "denzhel"}).status_code == 400
    assert client.post("/api/friends", json={"username": "fantasma"}).status_code == 404

    me = client.get("/api/auth/me").json()
    assert [c["username"] for c in lucia.get("/api/friends").json()["incoming"]] == ["denzhel"]
    assert [c["username"] for c in client.get("/api/friends").json()["outgoing"]] == ["lucia"]
    assert client.post(f"/api/friends/{lucia.get('/api/auth/me').json()['id']}/accept").status_code == 404  # no es suya
    assert lucia.post(f"/api/friends/{me['id']}/accept").json()["relation"] == "amigos"
    assert [c["username"] for c in client.get("/api/friends").json()["friends"]] == ["lucia"]


def test_mutual_requests_become_friendship(client):
    lucia = camper(client.app, "lucia")
    client.post("/api/friends", json={"username": "lucia"})
    res = lucia.post("/api/friends", json={"username": "denzhel"})
    assert res.json()["relation"] == "amigos"


def test_chat_polling_and_unread(client):
    lucia = camper(client.app, "lucia")
    lucia_id, my_id = friends(client, lucia)
    first = client.post(f"/api/chat/{lucia_id}", json={"body": "  ¿Repasamos óptica?  "}).json()
    assert first["body"] == "¿Repasamos óptica?" and first["mine"] is True
    assert lucia.get("/api/friends").json()["friends"][0]["unread"] == 1

    history = lucia.get(f"/api/chat/{my_id}").json()
    assert [m["body"] for m in history] == ["¿Repasamos óptica?"] and history[0]["mine"] is False
    assert lucia.get("/api/friends").json()["friends"][0]["unread"] == 0  # leído al abrir

    lucia.post(f"/api/chat/{my_id}", json={"body": "¡Sí! Llevo malvaviscos"})
    news = client.get(f"/api/chat/{lucia_id}?after={first['id']}").json()
    assert [m["body"] for m in news] == ["¡Sí! Llevo malvaviscos"]
    assert client.get(f"/api/chat/{lucia_id}?after={news[-1]['id']}").json() == []
    assert news[0]["created_at"].endswith("+00:00")
    assert client.post(f"/api/chat/{lucia_id}", json={"body": "   "}).status_code == 422


def test_chat_only_between_friends(client):
    lucia = camper(client.app, "lucia")
    extrano = camper(client.app, "extrano")
    lucia_id, my_id = friends(client, lucia)
    client.post(f"/api/chat/{lucia_id}", json={"body": "secreto"})
    extrano_id = extrano.get("/api/auth/me").json()["id"]
    assert client.post(f"/api/chat/{extrano_id}", json={"body": "hola"}).status_code == 403
    assert extrano.get(f"/api/chat/{my_id}").status_code == 403
    assert client.post("/api/chat/9999", json={"body": "hola"}).status_code == 403
    # Al dejar de ser amigos la conversación se cierra
    assert client.delete(f"/api/friends/{lucia_id}").status_code == 204
    assert lucia.get(f"/api/chat/{my_id}").status_code == 403


def test_share_files_validated_and_private(client):
    lucia = camper(client.app, "lucia")
    extrano = camper(client.app, "extrano")
    lucia_id, my_id = friends(client, lucia)

    res = client.post(f"/api/chat/{lucia_id}/file", data={"caption": "Guía del parcial"},
                      files={"file": ("../../guía parcial.pdf", PDF, "application/pdf")})
    assert res.status_code == 201, res.text
    msg = res.json()
    assert msg["body"] == "Guía del parcial"
    assert msg["file"]["name"] == "guía parcial.pdf" and msg["file"]["media_type"] == "application/pdf"
    url = msg["file"]["url"]
    stored = url.rsplit("/", 1)[-1]
    assert (client.app.state.settings.upload_dir / stored).exists()

    got = lucia.get(url)
    assert got.status_code == 200 and got.content == PDF
    assert got.headers["content-disposition"].startswith("attachment")
    assert "sandbox" in got.headers["content-security-policy"]
    assert extrano.get(url).status_code == 404  # no participa de la conversación

    img = client.post(f"/api/chat/{lucia_id}/file", files={"file": ("foto.png", PNG_1PX, "image/png")}).json()
    assert img["file"]["is_image"] is True
    assert lucia.get(img["file"]["url"]).headers["content-disposition"].startswith("inline")

    text = client.post(f"/api/chat/{lucia_id}/file", files={"file": ("resumen.md", "# Óptica\n".encode(), "text/markdown")})
    assert text.status_code == 201


def test_share_rejects_dangerous_or_big_files(client):
    lucia = camper(client.app, "lucia")
    lucia_id, _ = friends(client, lucia)
    url = f"/api/chat/{lucia_id}/file"
    assert client.post(url, files={"file": ("virus.exe", b"MZ\x90\x00binario", "application/pdf")}).status_code == 415
    assert client.post(url, files={"file": ("pagina.html", b"<script>alert(1)</script>", "text/html")}).status_code == 415
    assert client.post(url, files={"file": ("falso.pdf", b"<html>", "application/pdf")}).status_code == 415
    assert client.post(url, files={"file": ("bin.txt", b"hola\x00mundo", "text/plain")}).status_code == 415
    assert client.post(url, files={"file": ("vacio.txt", b"", "text/plain")}).status_code == 400
    big = PDF + b"0" * client.app.state.settings.max_share_bytes
    assert client.post(url, files={"file": ("grande.pdf", big, "application/pdf")}).status_code == 413


def test_share_note_and_save_to_my_notebook(client):
    lucia = camper(client.app, "lucia")
    lucia_id, my_id = friends(client, lucia)
    note = client.post("/api/notes", json={"title": "Apuntes de óptica", "tag": "fisica", "body": "Snell: n1 sen θ1 = n2 sen θ2"}).json()
    other = lucia.post("/api/notes", json={"title": "De Lucía"}).json()
    assert client.post(f"/api/chat/{lucia_id}/note/{other['id']}").status_code == 404  # solo notas propias

    msg = client.post(f"/api/chat/{lucia_id}/note/{note['id']}").json()
    assert msg["note"] == {"title": "Apuntes de óptica", "body": "Snell: n1 sen θ1 = n2 sen θ2", "tag": "fisica"}
    saved = lucia.post(f"/api/chat/messages/{msg['id']}/save-note")
    assert saved.status_code == 201 and saved.json()["title"] == "Apuntes de óptica"
    assert "Apuntes de óptica" in [n["title"] for n in lucia.get("/api/notes").json()]

    extrano = camper(client.app, "extrano")
    assert extrano.post(f"/api/chat/messages/{msg['id']}/save-note").status_code == 404
