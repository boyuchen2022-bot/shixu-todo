import json
from .test_todos import client  # noqa: F401


def test_preview_then_atomic_import(client):
    raw = json.dumps(
        [
            {"title": "添置纸笔"},
            {"title": "预约会议室", "category": "办公", "completed": True},
        ]
    )

    def post(text, files=None, **params):
        return client.post(
            "/api/chat",
            data={"message": text, "provider": "rules", **params},
            files=files,
        )

    file = {"file": ("tasks.json", raw)}
    assert post("分析附件", file).json()["action"] == "analyze"
    assert post("删除 #1", file).json()["action"] == "clarify"
    preview = post("提取任务并批量导入", file).json()
    assert len(preview["todos"]) == 2
    assert client.get("/api/todos").json() == []
    token = preview["confirm_token"]
    assert post("确认", confirm_token=token).status_code == 200
    assert post("确认", confirm_token=token).status_code == 409
    rows = client.get("/api/todos").json()
    assert len(rows) == 2 and rows[0]["category"] == "办公" and rows[0]["completed"]
