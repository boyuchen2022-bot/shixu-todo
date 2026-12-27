"""Revocable, opaque Bearer tokens. Role grants are always loaded from SQLite."""

import hashlib
import json
import secrets
import sqlite3
import time
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .db import DEFAULTS, connection, now

router = APIRouter(prefix="/api", tags=["身份与权限"])
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe(16))
Role = Literal["admin", "member", "viewer"]


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9_\u4e00-\u9fff.-]{3,32}$")
    password: SecretStr = Field(min_length=8, max_length=128)


class Assignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role


class Grants(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permissions: set[str]


def roles(db):
    return {
        row["name"]: json.loads(row["permissions"])
        for row in db.execute("SELECT * FROM roles")
    }


def public(user, mapping):
    return dict(
        id=user["id"],
        username=user["username"],
        role=user["role"],
        permissions=mapping[user["role"]],
    )


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue(db, uid):
    db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?)", (digest(token), uid, time.time() + 86400)
    )
    row = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    return {"token": token, "user": public(row, roles(db))}


def resolve(db, key):
    row = db.execute(
        """SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id
                       WHERE s.digest=? AND s.expires>?""",
        (key, time.time()),
    ).fetchone()
    if not row:
        raise HTTPException(
            401, "登录已失效，请重新登录", headers={"WWW-Authenticate": "Bearer"}
        )
    return {**public(row, roles(db)), "_key": key}


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not credentials:
        raise HTTPException(401, "请先登录", headers={"WWW-Authenticate": "Bearer"})
    with connection() as db:
        return resolve(db, digest(credentials.credentials))


def require(user, *permissions):
    if not set(permissions).issubset(user["permissions"]):
        raise HTTPException(403, "当前角色没有此操作权限")


def admin(user=Depends(current_user)):
    require(user, "users:manage")
    return user


@router.post("/auth/register", status_code=201)
def register(data: Credentials):
    pw = data.password.get_secret_value()
    if not pw.strip():
        raise HTTPException(422, "密码不能为空白")
    hashed = hasher.hash(pw)
    with connection(write=True) as db:
        try:
            row = db.execute(
                "INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,'member',?)",
                (data.username, hashed, now()),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "该用户名已被使用") from None
        return issue(db, row.lastrowid)


@router.post("/auth/login")
def login(data: Credentials):
    with connection() as db:
        row = db.execute(
            "SELECT * FROM users WHERE username=?", (data.username,)
        ).fetchone()
    try:
        hasher.verify(
            row["password_hash"] if row else dummy, data.password.get_secret_value()
        )
    except (VerificationError, InvalidHashError):
        raise HTTPException(401, "用户名或密码错误") from None
    if row is None:
        raise HTTPException(401, "用户名或密码错误")
    with connection(write=True) as db:
        return issue(db, row["id"])


@router.get("/auth/me")
def me(user=Depends(current_user)):
    return {k: v for k, v in user.items() if k != "_key"}


@router.post("/auth/logout")
def logout(user=Depends(current_user)):
    with connection(write=True) as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (user["_key"],))
        db.execute("DELETE FROM confirmations WHERE owner_id=?", (user["id"],))
    return {"ok": True}


@router.get("/admin/users")
def users(user=Depends(admin)):
    with connection() as db:
        grants = roles(db)
        return [
            public(r, grants)
            for r in db.execute("SELECT id,username,role FROM users ORDER BY id")
        ]


@router.patch("/admin/users/{uid}")
def assign(uid: int, data: Assignment, user=Depends(admin)):
    if uid == user["id"]:
        raise HTTPException(409, "不能更改自己的角色")
    with connection(write=True) as db:
        require(resolve(db, user["_key"]), "users:manage")
        if (
            uid <= 0
            or uid >= 2**63
            or not db.execute(
                "UPDATE users SET role=? WHERE id=?", (data.role, uid)
            ).rowcount
        ):
            raise HTTPException(404, "找不到该用户")
        db.execute("DELETE FROM confirmations WHERE owner_id=?", (uid,))
        return public(
            db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone(), roles(db)
        )


@router.get("/admin/roles")
def list_roles(user=Depends(admin)):
    with connection() as db:
        return roles(db)


@router.put("/admin/roles/{role}")
def set_roles(role: Role, data: Grants, user=Depends(admin)):
    if role == "admin" or not data.permissions.issubset(DEFAULTS["member"]):
        raise HTTPException(403, "管理员权限受保护")
    if "todo:read" not in data.permissions:
        raise HTTPException(422, "请保留基础的查看权限")
    if "todo:import" in data.permissions and "todo:create" not in data.permissions:
        raise HTTPException(422, "导入同时需要新建权限")
    with connection(write=True) as db:
        require(resolve(db, user["_key"]), "users:manage")
        db.execute(
            "UPDATE roles SET permissions=? WHERE name=?",
            (json.dumps(sorted(data.permissions)), role),
        )
        return roles(db)
