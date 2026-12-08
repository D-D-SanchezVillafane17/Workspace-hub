import pytest

BASE = {"title": "Cálculo II", "day_of_week": 0, "start_time": "08:00", "end_time": "09:40"}


def make(client, **over):
    res = client.post("/api/schedule", json={**BASE, **over})
    assert res.status_code == 201, res.text
    return res.json()


def test_create_list_get(client):
    note = make(client, location="Aula B-204", color="rosa", kind="examen")
    assert note["id"] > 0 and note["color"] == "rosa" and note["stack_order"] == 0
    assert client.get(f"/api/schedule/{note['id']}").json()["title"] == "Cálculo II"
    assert [n["id"] for n in client.get("/api/schedule").json()] == [note["id"]]
    assert client.get("/api/schedule?day=3").json() == []


@pytest.mark.parametrize("bad", [
    {"end_time": "07:00"},              # fin antes del inicio
    {"start_time": "8:00"},             # formato
    {"day_of_week": 7},
    {"color": "morado"},
    {"kind": "fiesta"},
    {"title": "   "},
])
def test_validation(client, bad):
    assert client.post("/api/schedule", json={**BASE, **bad}).status_code == 422


def test_new_postit_goes_on_top_of_stack(client):
    first = make(client, title="A")
    second = make(client, title="B")
    third = make(client, title="C")
    stack = [n["title"] for n in client.get("/api/schedule").json()]
    assert stack == ["C", "B", "A"]
    assert {first["id"], second["id"], third["id"]}


def test_send_to_back_rotates_stack(client):
    make(client, title="A")
    make(client, title="B")
    top = make(client, title="C")
    res = client.post(f"/api/schedule/{top['id']}/send-to-back")
    assert res.status_code == 200
    assert [n["title"] for n in res.json()] == ["B", "A", "C"]
    assert [n["stack_order"] for n in res.json()] == [0, 1, 2]
    # persiste
    assert [n["title"] for n in client.get("/api/schedule").json()] == ["B", "A", "C"]


def test_send_to_back_only_touches_its_slot(client):
    other = make(client, title="Otro día", day_of_week=2)
    make(client, title="A")
    top = make(client, title="B")
    client.post(f"/api/schedule/{top['id']}/send-to-back")
    assert client.get(f"/api/schedule/{other['id']}").json()["stack_order"] == 0


def test_patch_and_move_to_other_slot(client):
    make(client, title="Se queda")
    moving = make(client, title="Se mueve")
    res = client.patch(f"/api/schedule/{moving['id']}", json={"day_of_week": 4, "start_time": "16:00", "end_time": "18:00"})
    assert res.status_code == 200
    assert res.json()["day_of_week"] == 4 and res.json()["stack_order"] == 0


def test_patch_rejects_inverted_times(client):
    note = make(client)
    assert client.patch(f"/api/schedule/{note['id']}", json={"end_time": "07:00"}).status_code == 422


def test_delete_and_404(client):
    note = make(client)
    assert client.delete(f"/api/schedule/{note['id']}").status_code == 204
    assert client.get(f"/api/schedule/{note['id']}").status_code == 404
    assert client.delete(f"/api/schedule/{note['id']}").status_code == 404
    assert client.patch("/api/schedule/999", json={"title": "x"}).status_code == 404
    assert client.post("/api/schedule/999/send-to-back").status_code == 404
