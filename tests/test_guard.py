from fastapi.testclient import TestClient

from todo.main import app


def test_request_cap_and_headers(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_DB", str(tmp_path / "guard.db"))
    with TestClient(app) as c:
        assert "frame-ancestors" in c.get("/").headers["Content-Security-Policy"]
        assert (
            c.post("/api/import", files={"file": ("a.csv", b"0" * 1200000)}).status_code
            == 413
        )
        assert c.post("/api/auth/login", content=b"x" * 50000).status_code == 413
        assert c.get("/api/auth/me").headers["cache-control"] == "no-store"


def test_rate_limit_and_cloud_restriction(client, monkeypatch):
    assert (
        client.post(
            "/api/chat", data={"message": "新增 计划", "provider": "cloud"}
        ).status_code
        == 403
    )
    monkeypatch.setenv("TODO_RATE_LIMIT", "1")
    for _ in range(10):
        assert client.post("/api/auth/register", json={}).status_code == 422
    assert client.post("/api/auth/register", json={}).status_code == 429
