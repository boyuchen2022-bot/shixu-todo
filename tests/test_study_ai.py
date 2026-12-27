from datetime import timedelta

import pytest

from todo import ai, db, rooms


def send(c, message, provider="rules", **params):
    return c.post(
        "/api/study-chat",
        data={"message": message, "provider": provider, **params},
    )


def approve(c, preview):
    return send(c, "确认", confirm_token=preview["confirm_token"])


def tomorrow():
    return (rooms.clock().date() + timedelta(days=1)).isoformat()


def test_room_assistant_preview_confirm_and_cancel(client):
    free = send(client, "二楼明天14:00到16:00临窗区有空位吗").json()
    assert free["action"] == "availability" and free["date"] == tomorrow()
    assert free["seats"] == [f"B-{i:02d}" for i in range(1, 9)]
    preview = send(client, "预约明天下午两点到四点的b3").json()
    assert preview["confirm_label"] == "确认预约"
    assert (
        preview["date"] == tomorrow()
        and preview["start"] == "14:00"
        and preview["end"] == "16:00"
    )
    assert client.get("/api/bookings").json() == []
    assert approve(client, preview).json()["booking"]["code"] == "B-03"
    assert approve(client, preview).status_code == 409
    assert "B-03" in send(client, "我的预约").json()["reply"]
    row = client.get("/api/bookings").json()[0]
    assert row["status"] == "reserved"
    cancel = send(client, f"取消预约 #{row['id']}").json()
    assert cancel["confirm_label"] == "确认取消"
    assert client.get("/api/bookings").json()[0]["status"] == "reserved"
    assert approve(client, cancel).json()["booking"]["status"] == "cancelled"
    assert client.get("/api/bookings").json()[0]["status"] == "cancelled"


def test_user_binding_and_final_conflict(client):
    first = client.headers["Authorization"]
    preview = send(client, "预约明天 14:00 到 16:00 A-03").json()
    token = client.post(
        "/api/auth/register", json={"username": "other", "password": "testpass123"}
    ).json()["token"]
    client.headers["Authorization"] = "Bearer " + token
    assert approve(client, preview).status_code == 409
    booking = client.post(
        "/api/bookings",
        json={"code": "A-03", "date": tomorrow(), "start": "14:30", "end": "15:30"},
    ).json()
    client.headers["Authorization"] = first
    assert approve(client, preview).status_code == 409
    assert send(client, f"取消预约 #{booking['id']}").status_code == 409
    assert send(client, "预约明天14:00-16:00的A-03").json()["confirm_token"] is None
    assert client.get("/api/bookings").json() == []


def test_recheck_authority_and_stale_cancel(client):
    preview = send(client, "预约明天 14 点至 16 点 A-03").json()
    with db.connection(write=True) as conn:
        conn.execute("UPDATE users SET role='viewer' WHERE username='tester'")
    assert approve(client, preview).status_code == 403
    with db.connection(write=True) as conn:
        conn.execute("UPDATE users SET role='member' WHERE username='tester'")
    row = approve(client, preview).json()["booking"]
    cancel = send(client, "取消预约 A-03").json()
    assert client.patch(
        "/api/bookings/" + str(row["id"]),
        json={"code": "A-01", "date": tomorrow(), "start": "10:00", "end": "12:00"},
    ).is_success
    assert approve(client, cancel).status_code == 409
    assert client.get("/api/bookings").json()[0]["code"] == "A-01"


def test_study_task_and_file_forwarding(client):
    assert send(client, "新增 明天学习数学").json()["action"] == "create"
    preview = client.post(
        "/api/study-chat",
        data={"message": "提取学习计划并导入", "provider": "rules"},
        files={"file": ("x.txt", "- 听力练习\n- 阅读训练")},
    ).json()
    assert preview["confirm_label"] == "确认导入"
    assert len(client.get("/api/todos").json()) == 1
    assert len(approve(client, preview).json()["todos"]) == 2
    assert len(client.get("/api/todos").json()) == 3
    assert client.get("/api/bookings").json() == []


@pytest.mark.parametrize(
    "text",
    [
        "预约明天 A-01",
        "预约明天 10:00-11:00 A-02 或 B-03",
        "预约明天 10:00-11:00 A-25",
        "预约明天 10:00-09:00 A-01",
        "取消预约 #1 和 #2",
        "取消预约",
    ],
)
def test_specific_request_required(client, text):
    assert send(client, text).status_code == 422
    assert client.get("/api/bookings").json() == []


def test_model_must_match_the_request(client, monkeypatch):
    async def wrong(*args):
        return {"action": "预约"}

    monkeypatch.setattr(ai, "ask_json", wrong)
    assert send(client, "明天 A-03 14:00 到 16:00 有空吗", "ollama").status_code == 422
    assert (
        send(client, "预约明天14:00到16:00 A-03", "ollama").json()["action"] == "book"
    )
    assert send(client, "我的预约", "cloud").status_code == 403
    assert send(client, "不要预约 A-03", "ollama").json()["action"] == "clarify"
