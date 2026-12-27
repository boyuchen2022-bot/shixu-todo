"""Create local demo accounts once, without a hardcoded admin password."""

import os
import secrets
from datetime import date, timedelta

from dotenv import load_dotenv

from . import db, rooms, tasks
from .access import hasher


def seed():
    load_dotenv(db.ROOT / ".env")
    db.initialize()
    rooms.seed_demo()
    location = (
        db.ROOT / os.environ.get("TODO_DB", "data/todo.sqlite3")
    ).parent / "accounts.txt"
    accounts = [("mentor", "admin"), ("student", "member"), ("reader", "viewer")]
    items = [
        ("整理线性代数错题", "数学", "medium", -2, True),
        ("复习英语高频词汇", "外语", "low", 1, False),
        ("完成计算机网络习题", "课程", "high", 3, False),
        ("精读两篇英语阅读", "外语", "medium", 0, True),
        ("复习概率论第三章", "数学", "low", -1, False),
        ("阅读《乡土中国》", "学习", "medium", 1, False),
        ("整理今天的自习笔记", "复习", "high", 0, False),
    ]
    if location.exists():
        print("已保留现有账号信息。")
        return
    lines = [
        "Hi 自习室 · 仅供本机与验收使用，请勿提交、上传或公开分享",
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
