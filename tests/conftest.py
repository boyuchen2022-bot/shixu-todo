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


@pytest.fixture(autouse=True)
def isolate_config(monkeypatch):
    monkeypatch.setenv("TODO_RATE_LIMIT", "0")
    monkeypatch.setenv("CLOUD_ADMIN_ONLY", "1")
    monkeypatch.setenv("CLOUD_API_KEY", "")
