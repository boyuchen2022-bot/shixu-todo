"""All CRUD methods constrain by owner, including AI commands and imports."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from .access import current_user, require, resolve
from .db import connection, now

router = APIRouter(prefix="/api/todos", tags=["待办"])
Priority = Literal["high", "medium", "low"]


class Todo(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    priority: Priority = "medium"
    due_date: date | None = None
    completed: StrictBool = False
    category: str = Field(default="个人", min_length=1, max_length=24)


class Changes(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = Field(None, max_length=2000)
    priority: Priority | None = None
    due_date: date | None = None
    completed: StrictBool | None = None
    category: str | None = Field(None, min_length=1, max_length=24)

    @model_validator(mode="after")
    def check(self):
        if not self.model_fields_set or any(
            getattr(self, k) is None for k in self.model_fields_set - {"due_date"}
        ):
            raise ValueError("请提供有效的修改项")
        return self


def public(row):
    item = dict(row)
    item.pop("owner_id")
    item["completed"] = bool(item["completed"])
    return item


def find(db, uid, task_id):
    if not isinstance(task_id, int) or not 0 < task_id < 2**63:
        raise HTTPException(404, "未找到该待办")
    row = db.execute(
        "SELECT * FROM todos WHERE owner_id=? AND id=?", (uid, task_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "未找到该待办")
    return public(row)


def search(db, uid, keyword="", completed=None):
    sql = "SELECT * FROM todos WHERE owner_id=?"
    args = [uid]
    if keyword:
        sql += " AND (instr(lower(title),lower(?)) OR instr(lower(description),lower(?)) OR instr(lower(category),lower(?)))"
        args.extend([keyword] * 3)
    if completed is not None:
        sql += " AND completed=?"
        args.append(completed)
    return [public(row) for row in db.execute(sql + " ORDER BY id DESC", args)]


def insert_many(db, uid, items):
    count = db.execute(
        "SELECT count(*) FROM todos WHERE owner_id=?", (uid,)
    ).fetchone()[0]
    if count + len(items) > 3000:
        raise HTTPException(409, "单个账号最多保存 3000 条待办")
    result = []
    for task in items:
        data = task.model_dump(mode="json")
        data.update(owner_id=uid, stamp=now())
        cursor = db.execute(
            """INSERT INTO todos
            (owner_id,title,description,priority,due_date,category,completed,created_at,updated_at)
            VALUES (:owner_id,:title,:description,:priority,:due_date,:category,:completed,:stamp,:stamp)""",
            data,
        )
        result.append(find(db, uid, cursor.lastrowid))
    return result


def update(db, uid, task_id, changes):
    find(db, uid, task_id)
    data = changes.model_dump(mode="json", exclude_unset=True)
    data["updated_at"] = now()
    # Column names come exclusively from Changes, which forbids extra keys.
    fields = ",".join(f"{key}=?" for key in data)
    db.execute(
        f"UPDATE todos SET {fields} WHERE id=? AND owner_id=?",
        [*data.values(), task_id, uid],
    )
    return find(db, uid, task_id)


def remove(db, uid, task_id):
    before = find(db, uid, task_id)
    db.execute("DELETE FROM todos WHERE owner_id=? AND id=?", (uid, task_id))
    return before


@router.get("")
def list_todos(q: str = "", completed: bool | None = None, user=Depends(current_user)):
    require(user, "todo:read")
    with connection() as db:
        return search(db, user["id"], q, completed)


@router.get("/{task_id}")
def get_todo(task_id: int, user=Depends(current_user)):
    require(user, "todo:read")
    with connection() as db:
        return find(db, user["id"], task_id)


@router.post("", status_code=201)
def create_todo(item: Todo, user=Depends(current_user)):
    with connection(write=True) as db:
        require(resolve(db, user["_key"]), "todo:create")
        return insert_many(db, user["id"], [item])[0]


@router.patch("/{task_id}")
def change_todo(task_id: int, changes: Changes, user=Depends(current_user)):
    with connection(write=True) as db:
        require(resolve(db, user["_key"]), "todo:update")
        return update(db, user["id"], task_id, changes)


@router.delete("/{task_id}")
def delete_todo(task_id: int, user=Depends(current_user)):
    with connection(write=True) as db:
        require(resolve(db, user["_key"]), "todo:delete")
        return remove(db, user["id"], task_id)
