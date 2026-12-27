import asyncio
import csv
import io
import json

import pytest
from fastapi import HTTPException, UploadFile

from todo import db, tasks
from todo.files import attachment_text

from . import test_todos

client = test_todos.client


def upload(c, name, content):
    return c.post("/api/import", files={"file": (name, content)})


@pytest.mark.parametrize("ext", ["csv", "json"])
def test_export_roundtrip_and_owner_isolation(client, ext):
    data = {
        "title": "=1+1",
        "description": "+提醒，中文\n第二行,含有逗号",
        "category": "'@提醒",
        "completed": True,
        "priority": "low",
        "due_date": "2027-05-01",
    }
    assert client.post("/api/todos", json=data).status_code == 201
    export = client.get("/api/export", params={"format": ext})
    assert export.status_code == 200
    assert f"todos.{ext}" in export.headers["content-disposition"]
    if ext == "csv":
        text = export.content.decode("utf-8-sig")
        row = next(csv.DictReader(io.StringIO(text)))
        assert set(row) == set(data)
        assert row["title"] == "'=1+1"
        assert row["description"].startswith("'+")
    else:
        assert export.json() == [data]
    other = client.post(
        "/api/auth/register", json={"username": "other", "password": "other-test"}
    )
    client.headers["Authorization"] = "Bearer " + other.json()["token"]
    assert client.get("/api/export?format=json").json() == []
    assert upload(client, f"导出.{ext}", export.content).json() == {"count": 1}
    assert client.get("/api/export?format=json").json() == [data]


def test_import_validates_entire_batch_before_writing(client):
    failures = [
        ("bad.csv", "title,completed\n有效,1\n无效,其他", 422),
        ("bad.csv", "title,标题\n甲,乙", 422),
        ("bad.csv", "title\n甲,乙", 422),
        ("bad.csv", b"title\n\xff", 422),
        ("bad.json", '[{"title":"有效"},{"title":"有误","owner_id":2}]', 422),
        ("bad.json", '[{"title":"有误","due_date":"2025-02-29"}]', 422),
        ("bad.json", '[{"title":"甲","title":"乙"}]', 422),
        ("bad.json", "[]", 422),
        ("bad.json", '{"title":"不是数组"}', 422),
        ("bad.json", b"x" * (1024 * 1024 + 1), 413),
        ("many.csv", "title\n" + "任务\n" * 501, 413),
        ("bad.exe", "title\n甲", 415),
    ]
    for name, data, status in failures:
        response = upload(client, name, data)
        assert response.status_code == status, response.text
        assert response.json()["detail"]
    assert client.get("/api/todos").json() == []
    valid = "\ufeff标题,优先级,状态\n计划,高,未完成\n复盘,低,已完成"
    assert upload(client, "清单.CSV", valid).json() == {"count": 2}
    review, plan = client.get("/api/todos").json()
    assert review["completed"] and not plan["completed"]
    assert plan["priority"] == "high" and review["priority"] == "low"


def test_both_permissions_are_required(client):
    for grants in [["todo:read", "todo:create"], ["todo:export", "todo:import"]]:
        with db.connection(write=True) as conn:
            conn.execute(
                "UPDATE roles SET permissions=? WHERE name='member'",
                (json.dumps(grants),),
            )
        assert client.get("/api/export").status_code == 403
        assert upload(client, "a.csv", "title\n任务").status_code == 403


def test_rollback_on_failure_after_first_write(client, monkeypatch):
    insert = tasks.insert_many

    def fail_after_first(conn, uid, items):
        insert(conn, uid, items[:1])
        raise HTTPException(409, "模拟中途失败")

    monkeypatch.setattr(tasks, "insert_many", fail_after_first)
    assert upload(client, "a.csv", "title\n第一条\n第二条").status_code == 409
    assert client.get("/api/todos").json() == []


def read_attachment(name, text):
    upload = UploadFile(io.BytesIO(text.encode()), filename=name)
    return asyncio.run(attachment_text(upload))


def test_attachment_limits_and_normalization():
    raw = "计划\n- 先写报告\n- 再做总结\n"
    assert read_attachment("清单.md", raw) == raw
    text = read_attachment("计划.csv", "title,due_date,completed\n写报告,,0")
    assert "写报告" in text
    assert json.loads(text) == [{"title": "写报告", "completed": False}]
    text = read_attachment(
        "计划.json", '[{"title":"开会","description":"","due_date":null}]'
    )
    assert json.loads(text) == [{"title": "开会"}]
    for name, content in [("a.txt", "字" * 6001), ("a.csv", "title\n" + "任务\n" * 51)]:
        with pytest.raises(HTTPException) as exc:
            read_attachment(name, content)
        assert exc.value.status_code == 413
