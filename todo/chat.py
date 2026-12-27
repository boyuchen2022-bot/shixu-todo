"""The model proposes a limited plan. Only this service can execute it."""

import hashlib
import json
import os
import secrets
import time

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import ValidationError

from . import ai, files, tasks
from .access import User, require, resolve
from .db import connection

router = APIRouter(prefix="/api", tags=["智能助手"])


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def match_one(db, uid, plan):
    if plan.get("target_id"):
        return tasks.find(db, uid, plan["target_id"])
    rows = db.execute(
        "SELECT * FROM todos WHERE owner_id=? AND title=? LIMIT 2",
        (uid, plan.get("keyword")),
    ).fetchall()
    if len(rows) != 1:
        raise HTTPException(409, "标题不存在或存在重名，请改用 #编号。")
    return tasks.public(rows[0])


def execute(db, user, plan, confirmed=False):
    uid = user["id"]
    action = plan["action"]
    result = {
        "action": action,
        "provider": plan["provider"],
        "model": plan["model"],
        "reply": plan.get("reply", ""),
        "todos": [],
        "confirm_token": None,
    }
    require(user, "ai:use", "todo:read")
    if action in {"clarify", "analyze"}:
        return result
    if action == "query":
        rows = tasks.search(db, uid, plan.get("keyword", ""), plan.get("completed"))
        result.update(
            reply=f"找到 {len(rows)} 条待办。"
            + ("显示前 20 条。" if len(rows) > 20 else ""),
            todos=rows[:20],
        )
        return result
    if action not in {"create", "import", "update", "delete"}:
        raise HTTPException(422, "不支持的操作")
    require(user, "todo:" + action)
    if action in {"create", "import"}:
        require(user, "todo:create")
        items = [tasks.Todo.model_validate(item) for item in plan["items"]]
        if action == "create" or confirmed:
            rows = tasks.insert_many(db, uid, items)
            return {**result, "reply": f"已添加 {len(rows)} 条待办。", "todos": rows}
        result.update(
            reply=f"识别到 {len(items)} 条待办，请核对后确认导入。", todos=items
        )
    elif action == "update":
        before = match_one(db, uid, plan)
        changes = tasks.Changes.model_validate(plan["changes"])
        after = tasks.update(db, uid, before["id"], changes)
        result.update(reply="已更新待办。", todos=[after])
        return result
    else:
        row = match_one(db, uid, plan)
        if confirmed:
            if row["updated_at"] != plan["stamp"]:
                raise HTTPException(409, "待办已变化，请重新发起删除。")
            tasks.remove(db, uid, row["id"])
            return {**result, "reply": f"已删除待办 #{row['id']}。"}
        plan.update(target_id=row["id"], stamp=row["updated_at"])
        result.update(reply="确定删除以下待办吗？此操作无法撤销。", todos=[row])
    # The payload is held server-side, scoped to the user and valid for only five minutes.
    token = secrets.token_urlsafe(32)
    db.execute(
        "DELETE FROM confirmations WHERE owner_id=? OR expires<=?", (uid, time.time())
    )
    db.execute(
        "INSERT INTO confirmations VALUES(?,?,?,?)",
        (digest(token), uid, json.dumps(plan, ensure_ascii=False), time.time() + 300),
    )
    result["confirm_token"] = token
    return result


def local_only(user):
    return os.getenv("CLOUD_ADMIN_ONLY", "1") == "1" and user["role"] != "admin"


@router.get("/ai/status")
async def status(user: User):
    require(user, "ai:use")
    result = await ai.status()
    if local_only(user):
        result["providers"]["cloud"]["available"] = False
    return result


@router.post("/chat")
async def chat(
    user: User,
    message: str = Form(..., min_length=1, max_length=1000),
    provider: str = Form("auto", max_length=20),
    file: UploadFile | None = None,
    confirm_token: str | None = Form(None, max_length=100),
):
    require(user, "ai:use", "todo:read")
    attachment = await files.attachment_text(file) if file else ""
    try:
        if not confirm_token:
            if local_only(user):
                if provider == "cloud":
                    raise HTTPException(403, "当前配置仅允许管理员调用云端模型")
                if provider == "auto":
                    local = (await ai.status())["providers"]["ollama"]
                    provider = "ollama" if local["available"] else "rules"
            plan = await ai.plan(message, provider, attachment)
        with connection(write=True) as db:
            user = resolve(db, user["_key"])
            if confirm_token:
                row = db.execute(
                    "SELECT plan FROM confirmations WHERE digest=? AND owner_id=? AND expires>?",
                    (digest(confirm_token), user["id"], time.time()),
                ).fetchone()
                if not row or message != "确认":
                    raise HTTPException(409, "确认已失效，请重新发起操作。")
                plan = json.loads(row["plan"])
                db.execute(
                    "DELETE FROM confirmations WHERE digest=?", (digest(confirm_token),)
                )
            return execute(db, user, plan, confirmed=bool(confirm_token))
    except ai.AIError as err:
        raise HTTPException(422, str(err)) from None
    except ValidationError:
        raise HTTPException(422, "模型生成的待办字段无效，请调整指令。") from None
