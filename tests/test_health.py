from fastapi.testclient import TestClient

from todo.main import app


def test_health(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_DB", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        result = client.get("/api/health")
        assert result.status_code == 200
        assert result.json()["status"] == "ok"
