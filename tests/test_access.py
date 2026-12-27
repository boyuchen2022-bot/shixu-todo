import secrets
import time

import pytest
from fastapi.testclient import TestClient

from todo.main import app
from todo import db, access


@pytest.fixture
def sessions(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_DB", str(tmp_path / "test.sqlite3"))
    with TestClient(app) as c:
        password = secrets.token_urlsafe()
        with db.connection(write=True) as conn:
            conn.execute(
                "INSERT INTO users(username,password_hash,role,created_at) VALUES('mentor',?,'admin',?)",
                (access.hasher.hash(password), db.now()),
            )

        def sign(name, method="register"):
            response = c.post(
                "/api/auth/" + method, json={"username": name, "password": password}
            )
            assert response.is_success
            return {"Authorization": "Bearer " + response.json()["token"]}

        yield c, sign("mentor", "login"), sign("alice"), sign("bob")


def test_bearer_expiry_and_logout(sessions):
    c, admin, alice, bob = sessions
    assert c.get("/api/todos").status_code == 401
    assert (
        c.get("/api/todos", headers={"Authorization": "Bearer expired"}).status_code
        == 401
    )
    assert (
        c.post(
            "/api/auth/register",
            json={"username": "lisa", "role": "admin", "password": "not-accepted"},
        ).status_code
        == 422
    )
    assert (
        c.post(
            "/api/auth/register", json={"username": "alice", "password": "not-accepted"}
        ).status_code
        == 409
    )
    assert (
        c.post(
            "/api/auth/login", json={"username": "alice", "password": "not-accepted"}
        ).status_code
        == 401
    )
    assert c.post("/api/auth/logout", headers=alice).is_success
    assert c.get("/api/auth/me", headers=alice).status_code == 401
    with db.connection(write=True) as conn:
        conn.execute("UPDATE sessions SET expires=?", (time.time() - 1,))
    assert c.get("/api/auth/me", headers=bob).status_code == 401


def test_owner_scope_including_ai_and_confirm(sessions):
    c, admin, alice, bob = sessions
    item = c.post("/api/todos", json={"title": "专属记录"}, headers=alice).json()
    ref = str(item["id"])
    path = "/api/todos/" + ref
    assert c.get(path, headers=bob).status_code == 404
    assert c.get(path, headers=admin).status_code == 404
    assert c.patch(path, json={"completed": True}, headers=bob).status_code == 404
    assert c.delete(path, headers=bob).status_code == 404

    def chat(h, msg, **kw):
        return c.post(
            "/api/chat", headers=h, data=dict(provider="rules", message=msg, **kw)
        )

    assert chat(bob, "完成 #" + ref).status_code == 404
    token = chat(alice, "删除 #" + ref).json()["confirm_token"]
    assert chat(bob, "确认", confirm_token=token).status_code == 409
    assert not c.get(path, headers=alice).json()["completed"]


def test_rbac_takes_effect_without_relogin(sessions):
    c, admin, alice, bob = sessions
    assert c.get("/api/admin/users", headers=alice).status_code == 403
    assert (
        c.patch(
            "/api/admin/users/1", headers=admin, json={"role": "member"}
        ).status_code
        == 409
    )
    assert (
        c.patch("/api/admin/users/2", headers=alice, json={"role": "admin"}).status_code
        == 403
    )
    assert c.patch(
        "/api/admin/users/2", headers=admin, json={"role": "viewer"}
    ).is_success
    assert c.get("/api/auth/me", headers=alice).json()["role"] == "viewer"
    assert (
        c.post("/api/todos", json={"title": "禁止"}, headers=alice).status_code == 403
    )
    url = "/api/admin/roles/viewer"
    assert (
        c.put(
            url, headers=admin, json={"permissions": ["users:manage", "todo:read"]}
        ).status_code
        == 403
    )
    assert c.put(
        url, headers=admin, json={"permissions": ["ai:use", "todo:read"]}
    ).is_success
    assert (
        c.post(
            "/api/chat",
            headers=alice,
            data={"message": "新增 越权", "provider": "rules"},
        ).status_code
        == 403
    )
    assert c.put(
        url, headers=admin, json={"permissions": ["todo:read", "todo:create"]}
    ).is_success
    assert (
        c.post("/api/todos", json={"title": "允许"}, headers=alice).status_code == 201
    )
    assert c.get("/api/todos", headers=bob).json() == []
