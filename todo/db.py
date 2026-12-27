"""One SQLite connection per transaction, shared by all task entry points."""

import os
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MEMBER = [
    "todo:read",
    "todo:create",
    "todo:update",
    "todo:delete",
    "todo:import",
    "todo:export",
    "ai:use",
]
DEFAULTS = {
    "admin": [*MEMBER, "users:manage"],
    "member": MEMBER,
    "viewer": ["todo:read"],
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS roles (
    name TEXT PRIMARY KEY,
    permissions TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin','member','viewer')),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    priority TEXT NOT NULL CHECK(priority IN ('high','medium','low')),
    category TEXT NOT NULL,
    due_date TEXT,
    completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0,1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS confirmations (
    digest TEXT PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id),
    plan TEXT NOT NULL,
    expires REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS by_owner ON todos(owner_id, id DESC);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@contextmanager
def connection(write=False):
    path = ROOT / os.environ.get("TODO_DB", "data/todo.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT OR IGNORE INTO roles VALUES(?,?)",
            [(role, json.dumps(grants)) for role, grants in DEFAULTS.items()],
        )
