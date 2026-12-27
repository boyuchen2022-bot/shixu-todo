"""End-to-end checks of the room API with a frozen Beijing clock."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from todo import db, rooms
from todo.main import app

TODAY = "2027-01-09"
NEXT_DAY = "2027-01-10"
SLOT = {"code": "A-01", "date": TODAY, "start": "14:00", "end": "15:00"}


@pytest.fixture
def room(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_DB", str(tmp_path / "study.db"))
    monkeypatch.setattr(
        rooms, "clock", lambda: datetime(2027, 1, 9, 14, 10, tzinfo=rooms.BEIJING)
    )
    with TestClient(app) as c:

        def register(name):
            signup = c.post(
                "/api/auth/register",
                json={"username": name, "password": "fixture-only"},
            )
            assert signup.status_code == 201
            return {"Authorization": "Bearer " + signup.json()["token"]}

        users = {name: register(name) for name in ("alice", "bobby", "viewer", "admin")}
        with db.connection(write=True) as conn:
            conn.execute(
                "UPDATE users SET role=username WHERE username IN ('viewer','admin')"
            )
        yield c, users


def test_public_map_and_demo_privacy(room):
    c, h = room
    rooms.seed_demo()
    rooms.seed_demo()
    result = c.get("/api/seats").json()
    assert len(result["seats"]) == 48
    assert len({row["code"] for row in result["seats"]}) == 48
    assert {row["zone"] for row in result["seats"]} == {
        "临窗区",
        "开放区",
        "静音区",
        "专注区",
    }
    assert {row["status"] for row in result["seats"]} == {
        "available",
        "cleaning",
        "disabled",
        "occupied",
        "reserved",
    }
    assert [slot["time"] for slot in result["slots"]] == [
        f"{t:02d}:00" for t in range(8, 23, 2)
    ]
    assert result["recent"]
    for row in [r["booking"] for r in result["seats"] if r["booking"]] + result[
        "recent"
    ]:
        assert not {"id", "username", "note", "owner_id", "demo_name"} & row.keys()
    assert c.get("/api/bookings").status_code == 401
    assert c.post("/api/bookings", json=SLOT).status_code == 401
    assert c.get("/api/bookings?all=true", headers=h["viewer"]).status_code == 403
    assert c.get("/api/bookings", headers=h["alice"]).json() == []
    assert c.get("/api/bookings?all=true", headers=h["admin"]).json()


def test_complete_visit_and_persistence(room):
    c, h = room
    a = h["alice"]
    response = c.post("/api/bookings", headers=a, json={**SLOT, "note": "个人备注"})
    assert response.status_code == 201
    booking = response.json()
    url = "/api/bookings/" + str(booking["id"])
    assert booking["mine"] and booking["status"] == "reserved"
    assert (
        c.get("/api/seats", headers=a).json()["seats"][0]["booking"]["note"]
        == "个人备注"
    )
    stranger = c.get("/api/seats", headers=h["bobby"]).json()["seats"][0]["booking"]
    assert "note" not in stranger and not stranger["mine"]
    assert c.post(url + "/checkin", headers=a).json()["status"] == "occupied"
    assert c.post(url + "/checkin", headers=a).status_code == 409
    assert c.post(url + "/cancel", headers=a).status_code == 409
    assert c.patch(url, headers=a, json={**SLOT, "code": "A-02"}).status_code == 409
    assert (
        c.post(url + "/extend", headers=a, json={"minutes": 30}).json()["end"]
        == "15:30"
    )
    assert c.get("/api/seats").json()["seats"][0]["status"] == "occupied"
    assert c.post(url + "/leave", headers=a).json()["status"] == "completed"
    assert c.post(url + "/leave", headers=a).status_code == 409
    assert c.get("/api/seats").json()["seats"][0]["status"] == "available"
    with db.connection() as conn:
        row = conn.execute(
            "SELECT status,end,checked_at,left_at FROM bookings WHERE id=?",
            (booking["id"],),
        ).fetchone()
        assert tuple(row) == ("completed", "15:30", "14:10", "14:10")
    assert c.post("/api/bookings", headers=h["bobby"], json=SLOT).status_code == 201


@pytest.mark.parametrize(
    "changes",
    [
        {"date": "2027-02-29"},
        {"date": "2027-01-08"},
        {"start": "13:59"},
        {"end": "14:10"},
        {"start": "14:60"},
        {"start": "15:00"},
        {"end": "23:01"},
        {"date": NEXT_DAY, "start": "07:59"},
        {"date": "20270112"},
        {"owner_id": 17},
        {"note": "x" * 201},
    ],
)
def test_invalid_time_and_fields(room, changes):
    c, h = room
    assert (
        c.post(
            "/api/bookings", headers=h["alice"], json={**SLOT, **changes}
        ).status_code
        == 422
    )
    assert c.get("/api/bookings", headers=h["alice"]).json() == []


def test_role_and_owner_access(room):
    c, h = room
    assert c.post("/api/bookings", headers=h["viewer"], json=SLOT).status_code == 403
    assert (
        c.post(
            "/api/bookings", headers=h["alice"], json={**SLOT, "code": "C-05"}
        ).status_code
        == 404
    )
    result = c.post("/api/bookings", headers=h["alice"], json=SLOT).json()
    url = "/api/bookings/" + str(result["id"])
    assert (
        c.patch(url, headers=h["bobby"], json={**SLOT, "code": "A-02"}).status_code
        == 404
    )
    for action in ["cancel", "checkin", "leave", "extend"]:
        assert c.post(url + "/" + action, headers=h["bobby"]).status_code == 404
    assert (
        c.patch(
            "/api/seats/A-01", headers=h["alice"], json={"status": "disabled"}
        ).status_code
        == 403
    )
    assert (
        c.patch(
            "/api/seats/A-01", headers=h["admin"], json={"status": "cleaning"}
        ).status_code
        == 409
    )
    assert c.post(url + "/cancel", headers=h["admin"]).json()["status"] == "cancelled"
    for mode in ("cleaning", "disabled", "available"):
        assert (
            c.patch(
                "/api/seats/A-01", headers=h["admin"], json={"status": mode}
            ).json()["status"]
            == mode
        )
        assert c.get("/api/seats").json()["seats"][0]["status"] == mode
        status = c.post("/api/bookings", headers=h["alice"], json=SLOT).status_code
        assert status == (201 if mode == "available" else 409)


def test_adjacent_slots_rebooking_and_conflict(room):
    c, h = room
    a = h["alice"]
    b = h["bobby"]
    one = c.post("/api/bookings", headers=a, json={**SLOT, "note": "备考"}).json()
    url = "/api/bookings/" + str(one["id"])
    assert (
        c.post("/api/bookings", headers=a, json={**SLOT, "code": "A-02"}).status_code
        == 409
    )
    assert (
        c.post(
            "/api/bookings", headers=b, json={**SLOT, "start": "14:59", "end": "15:10"}
        ).status_code
        == 409
    )
    second = {**SLOT, "start": "15:00", "end": "16:00"}
    assert c.post("/api/bookings", headers=b, json=second).status_code == 201
    assert c.post(url + "/extend", headers=a, json={"minutes": 1}).status_code == 409
    assert c.patch(url, headers=a, json=second).status_code == 409
    assert c.get("/api/bookings", headers=a).json()[0]["start"] == "14:00"
    changed = c.patch(url, headers=a, json={**second, "code": "B-24"}).json()
    assert changed["code"] == "B-24" and changed["note"] == "备考"
    for start, end, expected in [
        ("14:30", "15:00", "available"),
        ("14:50", "16:00", "reserved"),
        ("16:00", "17:00", "available"),
    ]:
        params = {"date": TODAY, "start": start, "end": end}
        assert (
            c.get("/api/seats", params=params).json()["seats"][0]["status"] == expected
        )
        with db.connection() as conn:
            assert ("A-01" in rooms.available_codes(conn, **params)) == (
                expected == "available"
            )


def test_checkin_window_and_expiry(room, monkeypatch):
    c, h = room

    def at(hour, minute):
        monkeypatch.setattr(
            rooms,
            "clock",
            lambda: datetime(2027, 1, 9, hour, minute, tzinfo=rooms.BEIJING),
        )

    a = h["alice"]
    b = h["bobby"]
    first = c.post("/api/bookings", headers=a, json=SLOT).json()["id"]
    second = c.post(
        "/api/bookings", headers=b, json={**SLOT, "start": "15:00", "end": "16:00"}
    ).json()["id"]
    later = f"/api/bookings/{second}/checkin"
    assert c.post(later, headers=b).status_code == 409
    at(14, 45)
    assert c.post(later, headers=b).status_code == 409
    assert c.post(f"/api/bookings/{first}/cancel", headers=a).status_code == 200
    assert c.post(later, headers=b).status_code == 200
    assert (
        c.post("/api/bookings", headers=a, json={**SLOT, "start": "14:50"}).status_code
        == 409
    )
    c.post("/api/bookings", headers=a, json={**SLOT, "code": "B-02", "start": "14:50"})
    at(16, 0)
    finished = c.get("/api/bookings", headers=b).json()[0]
    assert finished["status"] == "completed"
    assert finished["checked_at"] == "14:45" and finished["left_at"] == "16:00"
    assert finished["duration"] == 75
    assert "expired" in [r["status"] for r in c.get("/api/bookings", headers=a).json()]
    assert c.get("/api/seats").json()["seats"][0]["status"] == "available"
    with db.connection() as conn, pytest.raises(HTTPException):
        rooms.available_codes(conn, TODAY, "14:00", "16:00")


def test_concurrent_double_booking_is_atomic(room):
    c, h = room
    with ThreadPoolExecutor(max_workers=2) as pool:

        def request(name):
            return c.post("/api/bookings", headers=h[name], json=SLOT).status_code

        assert sorted(pool.map(request, ["alice", "bobby"])) == [201, 409]
    with db.connection() as conn:
        assert conn.execute("SELECT count(*) FROM bookings").fetchone()[0] == 1
