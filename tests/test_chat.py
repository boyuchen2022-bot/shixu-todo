from .test_todos import client  # noqa: F401


def test_chat_executes_and_confirms(client):
    def chat(message, **kw):
        return client.post(
            "/api/chat", data=dict(message=message, provider="rules", **kw)
        )

    item = chat("新增 写周报").json()["todos"][0]
    ref = str(item["id"])
    assert chat("完成 #" + ref).json()["todos"][0]["completed"]
    assert chat("查询已完成的任务").json()["todos"][0]["id"] == item["id"]
    token = chat("删除 #" + ref).json()["confirm_token"]
    url = "/api/todos/" + ref
    assert client.get(url).status_code == 200
    client.patch(url, json={"title": "任务已修改"})
    assert chat("确认", confirm_token=token).status_code == 409
    token = chat("删除 #" + ref).json()["confirm_token"]
    assert chat("确认", confirm_token=token).status_code == 200
    assert chat("确认", confirm_token=token).status_code == 409
    assert client.get(url).status_code == 404
