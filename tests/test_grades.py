"""Calificaciones por curso con la fórmula Continental (C1 20 · EP 25 · C2 20 · EF 35)."""
import pytest

from app.schemas import GradeItemIn
from app.services.grades import DEFAULT_ITEMS, summarize
from tests.conftest import camper


def _items(c1=None, ep=None, c2=None, ef=None):
    return [i.model_copy(update={"score": s}) for i, s in zip(DEFAULT_ITEMS, (c1, ep, c2, ef))]


def test_defaults_are_continental(client):
    book = client.get("/api/grades", params={"course": "Cálculo II"}).json()
    assert book["saved"] is False and book["pass_mark"] == 10.5
    assert [(i["code"], i["weight"]) for i in book["items"]] == [("C1", 20), ("EP", 25), ("C2", 20), ("EF", 35)]
    assert book["summary"]["needed_final"] == 30.0 and book["summary"]["status"] == "imposible"


def test_needed_final_math():
    s = summarize(_items(12, 11, 14))
    # 12*.2 + 11*.25 + 14*.2 = 7.95 → (10.5 - 7.95) / .35 = 7.2857
    assert s.accumulated == 7.95 and s.needed_final == 7.29 and s.status == "en_curso"
    assert "Nota mínima necesaria en EF (35%) para aprobar (10.5): 7.29" in s.message
    assert s.average == pytest.approx(12.23, abs=0.01)


def test_already_passed_and_final_result():
    assert summarize(_items(20, 20, 20)).needed_final == 0.0
    assert summarize(_items(20, 20, 20)).status == "aprobado"
    done = summarize(_items(10, 10, 10, 11))  # 6.5 + 3.85 = 10.35 < 10.5
    assert done.accumulated == 10.35 and done.status == "desaprobado" and done.needed_final is None
    assert summarize(_items(11, 11, 11, 11)).status == "aprobado"
    assert summarize(_items(8, 8, 8, 8)).status == "desaprobado"
    assert summarize(_items(4, 4, 4)).status == "imposible"


def test_save_custom_weights_and_isolation(client):
    payload = {"course": "  Física I ", "items": [
        {"code": "c1", "label": "Consolidado 1", "weight": 30, "score": 15},
        {"code": "EF", "label": "Examen Final", "weight": 70},
    ]}
    book = client.put("/api/grades", json=payload).json()
    assert book["saved"] is True and book["items"][0]["code"] == "C1"
    assert book["summary"]["needed_final"] == pytest.approx((10.5 - 4.5) / 0.7, abs=0.01)
    # mismo curso con otro formato de nombre
    assert client.get("/api/grades", params={"course": "física  i"}).json()["saved"] is True
    other = camper(client.app, "lucia")
    assert other.get("/api/grades", params={"course": "Física I"}).json()["saved"] is False
    assert client.delete("/api/grades", params={"course": "Física I"}).status_code == 204
    assert client.get("/api/grades", params={"course": "Física I"}).json()["saved"] is False


@pytest.mark.parametrize("items", [
    [{"code": "C1", "label": "x", "weight": 50, "score": 21}, {"code": "EF", "label": "y", "weight": 50}],
    [{"code": "C1", "label": "x", "weight": 50}, {"code": "EF", "label": "y", "weight": 40}],
    [{"code": "C1", "label": "x", "weight": 50}, {"code": "c1", "label": "y", "weight": 50}],
])
def test_validation(client, items):
    assert client.put("/api/grades", json={"course": "X", "items": items}).status_code == 422


def test_requires_login(anon):
    assert anon.get("/api/grades", params={"course": "X"}).status_code == 401


def test_item_schema_rounds_code():
    assert GradeItemIn(code=" ep ", label="Parcial", weight=25).code == "EP"
