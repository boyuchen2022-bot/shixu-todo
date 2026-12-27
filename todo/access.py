"""Local-only development principal used by stages 2 and 3."""

from fastapi import HTTPException


def current_user():
    return {
        "id": 1,
        "username": "local",
        "role": "member",
        "permissions": [
            "todo:read",
            "todo:create",
            "todo:delete",
            "todo:update",
            "ai:use",
        ],
    }


def require(user, *permissions):
    if not set(permissions).issubset(user["permissions"]):
        raise HTTPException(403, "当前角色没有此操作权限")
