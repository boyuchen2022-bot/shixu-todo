"""Whole-app checks across restarts and the public/static boundary."""

import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from todo.main import app
from todo.seed import seed


@pytest.mark.parametrize(
    "name",
    [
        "/.env",
        "/data/accounts.txt",
        "/data/todo.sqlite3",
        "/static/.env",
        "/.git/config",
    ],
)
def test_private_data_outside_static(client, name):
    assert client.get(name).status_code == 404


def test_restart_with_same_database(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_DB", str(tmp_path / "restart.db"))
    creds = {"username": "restart", "password": str(uuid4())}
    with TestClient(app) as client:
        user = client.post("/api/auth/register", json=creds).json()
        client.headers["Authorization"] = "Bearer " + user["token"]
        assert (
            client.post("/api/todos", json={"title": "持久化验证"}).status_code == 201
        )
    with TestClient(app) as restarted:
        token = restarted.post("/api/auth/login", json=creds).json()["token"]
        r = restarted.get("/api/todos", headers={"Authorization": "Bearer " + token})
        assert [row["title"] for row in r.json()] == ["持久化验证"]


def test_seed_preserves_existing_users(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_DB", str(tmp_path / "seed.db"))
    seed()
    original = (tmp_path / "accounts.txt").read_bytes()
    seed()
    assert (tmp_path / "accounts.txt").read_bytes() == original
    with TestClient(app) as client:
        for line in original.decode("utf-8-sig").splitlines()[3:]:
            name, role, password = line.split()
            r = client.post(
                "/api/auth/login", json={"username": name, "password": password}
            )
            assert r.json()["user"]["role"] == role
            assert "password" not in json.dumps(r.json())


def test_duplicate_titles_require_explicit_target(client):
    for _ in range(2):
        assert client.post("/api/todos", json={"title": "周报"}).is_success
    result = client.post("/api/chat", data={"message": "删除周报", "provider": "rules"})
    assert result.status_code == 409
    assert len(client.get("/api/todos").json()) == 2
