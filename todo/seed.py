"""Create local demo accounts once, without a hardcoded admin password."""

import os
import secrets
from datetime import date, timedelta

from dotenv import load_dotenv

from . import db, tasks
from .access import hasher


def seed():
    load_dotenv(db.ROOT / ".env")
    db.initialize()
    location = (
        db.ROOT / os.environ.get("TODO_DB", "data/todo.sqlite3")
    ).parent / "accounts.txt"
    accounts = [("mentor", "admin"), ("student", "member"), ("reader", "viewer")]
    items = [
        ("完成项目初始化与依赖清单", "开发", "medium", -2, True),
        ("归档本周会议记录", "实习", "low", 1, False),
        ("准备项目演示讲稿", "答辩", "high", 3, False),
        ("核对 SQLite 查询结果", "开发", "medium", 0, True),
        ("补充附件导入样例", "开发", "low", -1, False),
        ("复习权限控制与令牌校验", "学习", "medium", 1, False),
        ("提交实习周报", "实习", "high", 0, False),
    ]
    if location.exists():
        print("已保留现有账号信息。")
        return
    lines = [
        "拾序 · 仅供本机与验收使用，请勿提交、上传或公开分享",
        "用户名    角色    独立随机密码",
        "",
    ]
    with db.connection(write=True) as conn:
        if conn.execute(
            "SELECT 1 FROM users WHERE username IN ('mentor','student','reader') OR role='admin'"
        ).fetchone():
            raise SystemExit("已有管理员或同名用户，已停止，未修改任何账号。")
        for username, role in accounts:
            password = secrets.token_urlsafe(15)
            uid = conn.execute(
                "INSERT INTO users(username,role,password_hash,created_at) VALUES(?,?,?,?)",
                (username, role, hasher.hash(password), db.now()),
            ).lastrowid
            lines.append(f"{username}    {role}    {password}")
            tasks.insert_many(
                conn,
                uid,
                [
                    tasks.Todo(
                        title=title,
                        category=group,
                        priority=prio,
                        completed=done,
                        due_date=date.today() + timedelta(days=delta),
                    )
                    for title, group, prio, delta, done in items
                ],
            )
        with open(
            location,
            "x",
            encoding="utf-8-sig",
            opener=lambda p, flags: os.open(p, flags, 0o600),
        ) as f:
            f.write("\n".join(lines) + "\n")
    print("本机测试账号已生成于数据库目录的 accounts.txt 中。")


if __name__ == "__main__":
    seed()
