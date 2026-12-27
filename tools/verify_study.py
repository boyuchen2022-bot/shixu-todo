"""Run from the project root: python tools/verify_study.py.

Requires local Ollama with qwen2.5:1.5b. Uses only generated identities and a
temporary database. Reports are replaced only after every check succeeds.
"""

import csv
import io
import json
import os
import secrets
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
OLLAMA = "http://127.0.0.1:11434"
MODEL = "qwen2.5:1.5b"
BOOKINGS = "SELECT id,owner_id,code,date,start,end,status FROM bookings ORDER BY id"
TASKS = "SELECT id,owner_id,title,due_date,priority,completed FROM todos ORDER BY id"
USERS = "SELECT id,role FROM users ORDER BY id"
PLAN = ("plan.txt", "- 听力练习\n- 阅读训练".encode(), "text/plain")


def public(data):
    """Never persist credentials, user names, HTTP headers or local paths."""
    if isinstance(data, list):
        return [public(item) for item in data]
    if isinstance(data, dict):
        private = {"token", "confirm_token", "password", "username", "_key"}
        return {k: public(v) for k, v in data.items() if k not in private}
    return data


class Trial:
    def __init__(self, client, path):
        self.client = client
        self.path = path
        self.auth = {}
        self.events = []
        self.calls = []

    def trace_ollama(self):
        """Observe the actual outbound HTTP exchange, using the original transport."""
        send = httpx.AsyncClient.send

        async def observed(client, request, **kwargs):
            response = await send(client, request, **kwargs)
            if str(request.url) == OLLAMA + "/api/chat":
                raw = response.json()
                self.calls.append(
                    {
                        "request": f"{request.method} {request.url.path}",
                        "http": response.status_code,
                        "model": raw["model"],
                        "created_at": raw["created_at"],
                        "done": raw["done"],
                        "eval_count": raw["eval_count"],
                        "duration_ms": round(raw["total_duration"] / 1_000_000),
                        "plan": json.loads(raw["message"]["content"]),
                    }
                )
            return response

        return patch.object(httpx.AsyncClient, "send", observed)

    def request(
        self, actor, method, path, expected=200, *, body=None, form=None, file=None
    ):
        record = {"actor": actor, "request": f"{method} {path}"}
        if body or form:
            record["input"] = public(body or form)
        if file:
            record["attachment"] = {
                "name": file[0],
                "text": file[1].decode("utf-8-sig"),
            }
        self.calls.clear()
        response = self.client.request(
            method,
            path,
            headers=self.auth.get(actor),
            json=body,
            data=form,
            files={"file": file} if file else None,
        )
        if response.status_code != expected:
            raise RuntimeError(
                f"{method} {path}: HTTP {response.status_code}, expected {expected}"
            )
        record["http"] = response.status_code
        if self.calls:
            record["ollama"] = self.calls.copy()
        if expected == 200 and path.startswith("/api/export"):
            record["content_type"] = response.headers["content-type"]
            record["response"] = (
                response.json()
                if "json" in path
                else response.content.decode("utf-8-sig")
            )
            result = response.content
        else:
            result = response.json()
            record["response"] = public(result)
        self.events.append(record)
        return result

    def read(self, sql):
        # An independent read-only connection sees only committed transactions.
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(row) for row in db.execute(sql)]
        self.events[-1]["sqlite"] = {"sql": sql, "rows": rows}
        return rows

    def chat(self, text, action, *, preview=None, file=None):
        form = {"provider": "ollama", "message": text}
        if preview:
            form["confirm_token"] = preview["confirm_token"]
        result = self.request("甲", "POST", "/api/study-chat", form=form, file=file)
        assert result["action"] == action and result["provider"] == "ollama"
        assert result["model"] == MODEL
        if preview:
            assert not self.calls and not result.get("confirm_token")
        else:
            assert len(self.calls) == 1 and self.calls[0]["done"]
            assert self.calls[0]["model"] == MODEL and self.calls[0]["http"] == 200
        return result

    def collect(self, title):
        events, self.events = self.events, []
        return {
            "project": "Hi 自习室",
            "scenario": title,
            "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "method": "FastAPI TestClient + 临时 SQLite，使用独立只读连接查询提交结果。",
            "actors": "甲、乙、丙均为临时会员，管理员仅在临时库中初始化。身份信息已移除。",
            "events": events,
        }


def permissions(t, admin, day):
    t.request("匿名", "GET", "/api/bookings", 401)
    for actor in ("甲", "乙", "丙", "管理员"):
        login = (
            admin
            if actor == "管理员"
            else {
                "username": "demo_" + secrets.token_hex(4),
                "password": secrets.token_urlsafe(20),
            }
        )
        if actor != "管理员":
            new = t.request(actor, "POST", "/api/auth/register", 201, body=login)
            assert new["user"]["role"] == "member"
            if actor == "甲":
                t.request(actor, "POST", "/api/auth/register", 409, body=login)
        session = t.request(actor, "POST", "/api/auth/login", body=login)
        t.auth[actor] = {"Authorization": "Bearer " + session["token"]}
        if actor == "乙":
            uid = session["user"]["id"]
    assert len(t.read(USERS)) == 4
    t.request("甲", "GET", "/api/admin/users", 403)
    t.request("甲", "GET", "/api/bookings?all=true", 403)
    t.request("甲", "PATCH", "/api/seats/B-01", 403, body={"status": "cleaning"})
    assert (
        t.read("SELECT status FROM seats WHERE code='B-01'")[0]["status"] == "available"
    )
    t.request("管理员", "PATCH", f"/api/admin/users/{uid}", body={"role": "viewer"})
    assert {r["id"]: r["role"] for r in t.read(USERS)}[uid] == "viewer"
    me = t.request("乙", "GET", "/api/auth/me")
    assert me["role"] == "viewer" and me["permissions"] == ["todo:read"]
    t.request("乙", "GET", "/api/todos")
    task = {"title": "自习复盘"}
    t.request("乙", "POST", "/api/todos", 403, body=task)
    t.request("乙", "GET", "/api/export?format=csv", 403)
    t.request(
        "乙",
        "POST",
        "/api/study-chat",
        403,
        form={"message": "我的预约", "provider": "ollama"},
    )
    assert not t.calls
    slot = {"code": "B-01", "date": day, "start": "09:00", "end": "10:00"}
    t.request("乙", "POST", "/api/bookings", 403, body=slot)
    assert not t.read(BOOKINGS)
    grants = {"permissions": ["todo:read", "todo:create"]}
    t.request("管理员", "PUT", "/api/admin/roles/viewer", body=grants)
    viewer = t.read("SELECT permissions FROM roles WHERE name='viewer'")[0]
    assert set(json.loads(viewer["permissions"])) == set(grants["permissions"])
    created = t.request("乙", "POST", "/api/todos", 201, body=task)
    assert t.read(TASKS)[0]["owner_id"] == uid
    t.request("甲", "DELETE", f"/api/todos/{created['id']}", 404)
    assert t.read(TASKS)[0]["title"] == task["title"]
    t.request(
        "管理员", "PUT", "/api/admin/roles/viewer", body={"permissions": ["todo:read"]}
    )
    t.request("乙", "POST", "/api/todos", 403, body=task)
    t.request("管理员", "PATCH", f"/api/admin/users/{uid}", body={"role": "member"})
    t.request("乙", "DELETE", f"/api/todos/{created['id']}")
    assert not t.read(TASKS)
    t.request("管理员", "POST", "/api/auth/logout")
    t.request("管理员", "GET", "/api/auth/me", 401)
    return t.collect("注册登录、角色与动态授权、越权拒绝及注销失效")


def study(t):
    status = t.request("甲", "GET", "/api/ai/status")
    assert status["providers"]["ollama"]["available"], (
        "请启动本地 Ollama 并准备 " + MODEL
    )
    seats = t.chat("明天14:00到16:00临窗区有空位吗", "availability")
    assert "A-03" in seats["seats"]
    preview = t.chat("帮我预约明天14:00到16:00的 A-03", "book")
    assert not t.read(BOOKINGS)
    booking = t.chat("确认", "book", preview=preview)["booking"]
    row = t.read(BOOKINGS)[0]
    assert row["status"] == "reserved" and row["code"] == "A-03"
    assert all(
        booking[k] == row[k] for k in ("id", "code", "date", "start", "end", "status")
    )
    slot = {k: row[k] for k in ("code", "date", "start", "end")}
    t.request("乙", "POST", "/api/bookings", 409, body=slot)
    t.request("乙", "POST", f"/api/bookings/{row['id']}/cancel", 404)
    assert t.read(BOOKINGS) == [row]
    assert "A-03" in t.chat("我的预约", "my_bookings")["seats"]
    preview = t.chat(f"取消预约 #{row['id']}", "cancel")
    assert t.read(BOOKINGS) == [row]
    t.chat("确认", "cancel", preview=preview)
    assert t.read(BOOKINGS) == [{**row, "status": "cancelled"}]
    task = t.chat("新增 明天学习数学", "create")["todos"][0]
    stored = t.read(TASKS)[0]
    assert "数学" in stored["title"] and stored["due_date"] == row["date"]
    assert t.chat("查询未完成任务", "query")["todos"] == [task]
    t.chat(f"完成 #{task['id']}", "update")
    assert t.read(TASKS) == [{**stored, "completed": 1}]
    preview = t.chat(f"删除 #{task['id']}", "delete")
    assert t.read(TASKS)[0]["id"] == task["id"]
    t.chat("确认", "delete", preview=preview)
    assert not t.read(TASKS)
    return t.collect("Ollama 查座、确认预约、冲突检查、取消与学习任务增删改查")


def files(t):
    analysis = t.chat("分析学习计划，分别列出两项任务", "analyze", file=PLAN)
    assert "听力" in analysis["reply"] and "阅读" in analysis["reply"]
    assert not t.read(TASKS)
    preview = t.chat("提取学习计划并导入", "import", file=PLAN)
    assert [item["title"] for item in preview["todos"]] == ["听力练习", "阅读训练"]
    assert not t.read(TASKS)
    t.chat("确认", "import", preview=preview)
    rows = t.read(TASKS)
    assert [row["title"] for row in rows] == ["听力练习", "阅读训练"]
    invalid = (
        "invalid.csv",
        "标题,优先级\n课程笔记,中\n错题,错误值".encode(),
        "text/csv",
    )
    t.request("甲", "POST", "/api/import", 422, file=invalid)
    assert t.read(TASKS) == rows
    exports = {}
    for ext, mime in (("csv", "text/csv"), ("json", "application/json")):
        raw = t.request("甲", "GET", "/api/export?format=" + ext)
        exports[ext] = ("todos." + ext, raw, mime)
    decoded = json.loads(exports["json"][1])
    csv_rows = list(csv.DictReader(io.StringIO(exports["csv"][1].decode("utf-8-sig"))))
    assert [r["title"] for r in csv_rows] == [r["title"] for r in decoded]
    for actor, ext in (("乙", "csv"), ("丙", "json")):
        assert not t.request(actor, "GET", "/api/todos")
        result = t.request(actor, "POST", "/api/import", file=exports[ext])
        assert result["count"] == 2
        assert len(t.read(TASKS)) == (4 if actor == "乙" else 6)
        restored = json.loads(t.request(actor, "GET", "/api/export?format=json"))
        assert restored[::-1] == decoded
    return t.collect("Ollama 附件分析与确认导入、无效批次拦截、CSV 和 JSON 跨账号往返")


def main():
    if not __debug__:
        raise SystemExit("请使用未开启 -O 优化的 Python 运行验证。")
    sys.path.insert(0, str(ROOT))
    with TemporaryDirectory(prefix="hi-study-") as temp:
        path = Path(temp).resolve() / "verify.sqlite3"
        env = {
            "TODO_DB": str(path),
            "CLOUD_API_KEY": "",
            "OLLAMA_BASE_URL": OLLAMA,
            "OLLAMA_MODEL": MODEL,
            "CLOUD_MODEL": "disabled",
        }
        with patch.dict(os.environ, env):
            from todo import access, db, rooms
            from todo.main import app

            with TestClient(app) as client:
                trial = Trial(client, path)
                admin = {
                    "username": "admin_" + secrets.token_hex(4),
                    "password": secrets.token_urlsafe(20),
                }
                with db.connection(write=True) as conn:
                    actual = Path(
                        conn.execute("PRAGMA database_list").fetchone()["file"]
                    )
                    if not actual.samefile(path):
                        raise RuntimeError("临时数据库路径不匹配")
                    conn.execute(
                        "INSERT INTO users(username,role,password_hash,created_at) VALUES(?,'admin',?,?)",
                        (
                            admin["username"],
                            access.hasher.hash(admin["password"]),
                            db.now(),
                        ),
                    )
                day = (rooms.clock().date() + timedelta(days=1)).isoformat()
                with trial.trace_ollama():
                    reports = {
                        "04-permissions.json": permissions(trial, admin, day),
                        "03-ollama.json": study(trial),
                        "05-files.json": files(trial),
                    }
    folder = ROOT / "docs" / "evidence"
    folder.mkdir(parents=True, exist_ok=True)
    for name, report in reports.items():
        output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        (folder / name).write_text(output, encoding="utf-8")
        print(f"{name}: {len(report['events'])} HTTP 请求验证通过")


if __name__ == "__main__":
    main()
