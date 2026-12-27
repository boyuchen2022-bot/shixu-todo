import pytest
from fastapi.testclient import TestClient
from todo.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_DB", str(tmp_path / "test.sqlite3"))
    with TestClient(app) as c:
        account = c.post(
            "/api/auth/register",
            json={"username": "tester", "password": "testing-test"},
        ).json()
        c.headers.update({"Authorization": "Bearer " + account["token"]})
        yield c


def test_lifecycle(client):
    c = client
    assert c.get("/").status_code == 200
    assert c.get("/api/todos").json() == []
    assert c.post("/api/todos", json={"title": "  "}).status_code == 422
    assert c.post("/api/todos", json={"title": "x", "owner_id": 4}).status_code == 422
    r = c.post("/api/todos", json={"title": "准备周报", "due_date": "2027-01-01"})
    assert r.status_code == 201
    url = "/api/todos/" + str(r.json()["id"])
    assert c.get(url).json()["title"] == "准备周报"
    assert (
        c.patch(url, json={"completed": True, "due_date": None}).json()["completed"]
        is True
    )
    assert c.patch(url, json={"priority": None}).status_code == 422
    assert len(c.get("/api/todos", params={"q": "周报", "completed": True}).json()) == 1
    assert c.delete(url).status_code == 200
    assert c.get(url).status_code == 404
