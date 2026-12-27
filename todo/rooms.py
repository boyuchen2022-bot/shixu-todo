"""Hi 自习室：所有渠道在同一 SQLite 写事务内检查预约冲突。"""

import re
from datetime import date as CalendarDate
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field

from .access import User, bearer, current_user, resolve
from .db import connection

router = APIRouter(prefix="/api", tags=["自习室座位与预约"])
BEIJING = timezone(timedelta(hours=8))
OPEN, CLOSE = "08:00", "23:00"
TYPES = {
    "临窗区": "临窗单人座",
    "开放区": "标准座位",
    "静音区": "静音单人座",
    "专注区": "独立隔间",
}
ZONES = {
    f"{floor}-{n:02d}": "临窗区"
    if n <= 8
    else "开放区"
    if n <= 16
    else "静音区"
    if n <= 20
    else "专注区"
    for floor in "AB"
    for n in range(1, 25)
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS seats (
    code TEXT PRIMARY KEY,
    floor TEXT NOT NULL,
    zone TEXT NOT NULL,
    type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available','cleaning','disabled'))
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER REFERENCES users(id),
    demo_name TEXT,
    code TEXT NOT NULL REFERENCES seats(code),
    date TEXT NOT NULL,
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('reserved','occupied','completed','cancelled')),
    checked_at TEXT,
    left_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK ((owner_id IS NULL) <> (demo_name IS NULL)),
    CHECK ('08:00' <= start AND start < end AND end <= '23:00')
);
CREATE INDEX IF NOT EXISTS by_seat_date ON bookings(date, code, start, end);
CREATE INDEX IF NOT EXISTS by_member_date ON bookings(owner_id, date, start);
"""
BOOKINGS = """SELECT b.*, coalesce(u.username,b.demo_name) AS username
              FROM bookings b LEFT JOIN users u ON b.owner_id=u.id"""
# Times are local, canonical HH:mm. Intervals are half-open, so adjacent orders are valid.
ACTIVE = """date=:date AND status IN ('reserved','occupied')
             AND (date>:today OR (date=:today AND end>:now))
             AND min(start,coalesce(checked_at,start))<:end AND end>:start"""


def clock():
    return datetime.now(BEIJING)


def hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def to_minutes(value):
    return int(value[:2]) * 60 + int(value[-2:])


def zone_for(code: str) -> str:
    if not isinstance(code, str) or code not in ZONES:
        raise HTTPException(404, "不存在这个座位，请检查楼层与编号")
    return ZONES[code]


def initialize():
    with connection() as db:
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT OR IGNORE INTO seats(code,floor,zone,type) VALUES (?,?,?,?)",
            [(code, code[0], zone, TYPES[zone]) for code, zone in ZONES.items()],
        )


def seed_demo():
    """Populate only an empty room. Demo reservations use aliases and cannot sign in."""
    initialize()
    stamp = clock()
    today = stamp.date()
    minute = stamp.hour * 60 + stamp.minute
    with connection(write=True) as db:
        if db.execute("SELECT 1 FROM bookings LIMIT 1").fetchone():
            return
        db.execute("UPDATE seats SET status='cleaning' WHERE code IN ('A-08','B-19')")
        db.execute("UPDATE seats SET status='disabled' WHERE code IN ('A-19','B-12')")
        aliases = (
            "小夏",
            "阿远",
            "林一",
            "安宁",
            "小李",
            "未央",
            "今朝",
            "佳佳",
            "子墨",
            "阿青",
            "宁宁",
            "苏然",
            "文竹",
            "星野",
            "云舒",
            "阿团",
            "小徐",
            "芊芊",
            "果果",
            "安安",
            "思源",
            "小易",
        )

        def add(code, day, left, right, status, index):
            created = min(
                stamp, datetime(day.year, day.month, day.day, 7, tzinfo=BEIJING)
            )
            db.execute(
                """INSERT INTO bookings(code,date,start,end,status,checked_at,
                      left_at,demo_name,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (
                    code,
                    day.isoformat(),
                    hhmm(left),
                    hhmm(right),
                    status,
                    hhmm(left) if status != "reserved" else None,
                    hhmm(right) if status == "completed" else None,
                    aliases[index % len(aliases)],
                    created.isoformat(),
                    stamp.isoformat(),
                ),
            )

        # Earlier sessions make the hourly chart and recent usage meaningful.
        for delta in (1, 0):
            for index, code in enumerate(
                [
                    "B-15",
                    "A-22",
                    "A-12",
                    "B-02",
                    "A-07",
                    "B-04",
                    "A-16",
                    "B-20",
                    "A-09",
                    "B-18",
                    "A-01",
                    "A-24",
                ]
            ):
                left = 480 + 30 * (index // 3)
                right = left + 60 + 30 * (index % 4)
                if delta or right <= minute:
                    add(
                        code,
                        today - timedelta(days=delta),
                        left,
                        right,
                        "completed",
                        index,
                    )
        active = [
            "A-03",
            "A-06",
            "A-11",
            "A-14",
            "A-18",
            "A-21",
            "B-01",
            "B-03",
            "B-06",
            "B-08",
            "B-13",
            "B-17",
            "B-21",
            "B-23",
        ]
        later = ["A-02", "A-05", "A-13", "A-23", "B-07", "B-11", "B-22"]
        if minute < 1380:
            anchor = max(480, minute // 30 * 30)
            for i, code in enumerate(active):
                occupied = minute >= 480
                add(
                    code,
                    today,
                    max(480, anchor - 30 * (1 + i % 5)),
                    min(1380, anchor + 60 + 30 * (i % 6)),
                    "occupied" if occupied else "reserved",
                    i,
                )
            for i, code in enumerate(later):
                left = min(1350, anchor + 30 * (1 + i % 5))
                add(
                    code,
                    today,
                    left,
                    min(1380, left + 60 + 30 * (i % 3)),
                    "reserved",
                    i + len(active),
                )
        for i, code in enumerate(later[:5]):
            add(
                code,
                today + timedelta(days=1),
                540 + 60 * i,
                660 + 60 * i,
                "reserved",
                i + 2,
            )


def optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    return current_user(credentials) if credentials else None


def require_member(user):
    if user["role"] not in {"admin", "member"}:
        raise HTTPException(403, "访客只有查看权限，无法操作预约")


def parse_date(value):
    try:
        if (
            not isinstance(value, str)
            or CalendarDate.fromisoformat(value).isoformat() != value
        ):
            raise ValueError
    except ValueError:
        raise HTTPException(422, "日期格式应为 YYYY-MM-DD") from None


def validate_slot(date, start, end, stamp, *, historical=False):
    parse_date(date)
    if not all(
        isinstance(t, str) and re.fullmatch(r"[0-2][0-9]:[0-5][0-9]", t)
        for t in (start, end)
    ):
        raise HTTPException(422, "开始和结束时间请使用 HH:mm 格式")
    if not OPEN <= start < end <= CLOSE:
        raise HTTPException(422, "营业时间为 08:00–23:00，结束时间须晚于开始时间")
    today = stamp.date().isoformat()
    now = stamp.strftime("%H:%M")
    if not historical and (
        date < today
        or (date == today and (end <= now or start < hhmm(to_minutes(now) // 30 * 30)))
    ):
        raise HTTPException(422, "预约时间已过，请选择当前或后续时段")
    return {"date": date, "start": start, "end": end, "today": today, "now": now}


def state(row, stamp):
    if row["status"] in {"cancelled", "completed"}:
        return row["status"]
    if (row["date"], row["end"]) <= (stamp.date().isoformat(), stamp.strftime("%H:%M")):
        return "completed" if row["status"] == "occupied" else "expired"
    return row["status"]


def present(row, user, stamp):
    mine = bool(user and user["id"] == row["owner_id"])
    result = {k: row[k] for k in ("code", "date", "start", "end")}
    result.update(status=state(row, stamp), mine=mine)
    if mine or (user and user["role"] == "admin"):
        checked = row["checked_at"]
        finished = row["left_at"]
        elapsed = 0
        if checked:
            if result["status"] == "completed" and not finished:
                finished = row["end"]
            elapsed = max(
                0, to_minutes(finished or stamp.strftime("%H:%M")) - to_minutes(checked)
            )
        result.update(
            id=row["id"],
            username=row["username"],
            note=row["note"],
            checked_at=checked,
            left_at=finished,
            duration=elapsed,
        )
    return result


def order(db, user, booking_id):
    if not isinstance(booking_id, int) or not 0 < booking_id < 2**63:
        raise HTTPException(404, "没有找到该预约")
    row = db.execute(BOOKINGS + " WHERE b.id=?", (booking_id,)).fetchone()
    if not row or (user["role"] != "admin" and user["id"] != row["owner_id"]):
        raise HTTPException(404, "没有找到该预约")
    return row


def available_codes(db, date: str, start: str, end: str):
    slot = validate_slot(date, start, end, clock())
    return [
        r[0]
        for r in db.execute(
            f"""SELECT code FROM seats WHERE status='available'
          AND code NOT IN (SELECT code FROM bookings WHERE {ACTIVE}) ORDER BY code""",
            slot,
        )
    ]


def check_free(db, code, owner_id, slot, exclude=0):
    zone_for(code)
    if (
        db.execute("SELECT status FROM seats WHERE code=?", (code,)).fetchone()[0]
        != "available"
    ):
        raise HTTPException(409, "该座位清洁中或已停用，请选择其他座位")
    conflict = db.execute(
        f"""SELECT code FROM bookings WHERE {ACTIVE}
                   AND id<>:exclude AND (code=:code OR owner_id=:uid) LIMIT 1""",
        {**slot, "exclude": exclude, "code": code, "uid": owner_id},
    ).fetchone()
    if conflict:
        if conflict["code"] == code:
            raise HTTPException(409, "该座位在所选时段已有预约")
        raise HTTPException(409, "同一会员在此时段已有其他预约")


class BookingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    code: str = Field(max_length=8)
    date: str = Field(max_length=10)
    start: str = Field(max_length=5)
    end: str = Field(max_length=5)
    note: str = Field(default="", max_length=200)


class Extension(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minutes: int = Field(default=30, strict=True, gt=0, le=900)


class Maintenance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["cleaning", "disabled", "available"]


def create_booking(
    db, user, code: str, date: str, start: str, end: str, note: str = ""
):
    require_member(user)
    stamp = clock()
    if not isinstance(note, str) or len(note) > 200:
        raise HTTPException(422, "预约备注最多 200 字")
    slot = validate_slot(date, start, end, stamp)
    check_free(db, code, user["id"], slot)
    cursor = db.execute(
        """INSERT INTO bookings(owner_id,code,date,start,end,note,status,created_at,updated_at)
                      VALUES(?,?,?,?,?,?,'reserved',?,?)""",
        (
            user["id"],
            code,
            date,
            start,
            end,
            note,
            stamp.isoformat(),
            stamp.isoformat(),
        ),
    )
    return present(order(db, user, cursor.lastrowid), user, stamp)


def change_booking(db, user, booking_id: int, action: str, minutes: int = 30):
    require_member(user)
    stamp = clock()
    row = order(db, user, booking_id)
    current = state(row, stamp)
    now = stamp.strftime("%H:%M")
    if action == "cancel":
        if current != "reserved":
            raise HTTPException(409, "仅待签到的有效预约可取消")
        db.execute(
            "UPDATE bookings SET status='cancelled',updated_at=? WHERE id=?",
            (stamp.isoformat(), booking_id),
        )
    elif action == "checkin":
        if current != "reserved":
            raise HTTPException(409, "该预约当前不能签到")
        if (
            row["date"] != stamp.date().isoformat()
            or to_minutes(now) + 15 < to_minutes(row["start"])
            or now < OPEN
        ):
            raise HTTPException(409, "请在营业时间内、预约开始前 15 分钟起签到")
        slot = validate_slot(row["date"], now, row["end"], stamp)
        check_free(db, row["code"], row["owner_id"], slot, booking_id)
        db.execute(
            "UPDATE bookings SET status='occupied',checked_at=?,updated_at=? WHERE id=?",
            (now, stamp.isoformat(), booking_id),
        )
    elif action == "leave":
        if current != "occupied":
            raise HTTPException(409, "仅使用中的座位可结束自习")
        db.execute(
            "UPDATE bookings SET status='completed',left_at=?,updated_at=? WHERE id=?",
            (now, stamp.isoformat(), booking_id),
        )
    elif action == "extend":
        if current not in {"reserved", "occupied"}:
            raise HTTPException(409, "仅有效预约可延长")
        if type(minutes) is not int or not 0 < minutes <= 900:
            raise HTTPException(422, "请指定有效的延长分钟数")
        end = hhmm(to_minutes(row["end"]) + minutes)
        slot = validate_slot(row["date"], row["end"], end, stamp)
        check_free(db, row["code"], row["owner_id"], slot, booking_id)
        db.execute(
            "UPDATE bookings SET end=?,updated_at=? WHERE id=?",
            (end, stamp.isoformat(), booking_id),
        )
    else:
        raise HTTPException(422, "不支持此操作")
    return present(order(db, user, booking_id), user, stamp)


def my_bookings(db, user, *, all_users=False):
    if all_users and user["role"] != "admin":
        raise HTTPException(403, "仅管理员能查看所有订单")
    statement, params = (
        ("", ()) if all_users else (" WHERE b.owner_id=?", (user["id"],))
    )
    rows = db.execute(
        BOOKINGS + statement + " ORDER BY b.date DESC,b.start DESC,b.id DESC", params
    )
    stamp = clock()
    return [present(row, user, stamp) for row in rows]


@router.get("/bookings")
def history(user: User, all_users: Annotated[bool, Query(alias="all")] = False):
    with connection() as db:
        return my_bookings(db, user, all_users=all_users)


@router.post("/bookings", status_code=201)
def book(data: BookingInput, user: User):
    with connection(write=True) as db:
        return create_booking(db, resolve(db, user["_key"]), **data.model_dump())


@router.patch("/bookings/{booking_id}")
def rebook(booking_id: int, data: BookingInput, user: User):
    with connection(write=True) as db:
        user = resolve(db, user["_key"])
        require_member(user)
        stamp = clock()
        row = order(db, user, booking_id)
        if state(row, stamp) != "reserved":
            raise HTTPException(409, "仅待签到的预约可改签")
        slot = validate_slot(data.date, data.start, data.end, stamp)
        check_free(db, data.code, row["owner_id"], slot, booking_id)
        note = data.note if "note" in data.model_fields_set else row["note"]
        db.execute(
            """UPDATE bookings SET code=?,date=?,start=?,end=?,note=?,updated_at=?
                      WHERE id=?""",
            (
                data.code,
                data.date,
                data.start,
                data.end,
                note,
                stamp.isoformat(),
                booking_id,
            ),
        )
        return present(order(db, user, booking_id), user, stamp)


@router.post("/bookings/{booking_id}/{action}")
def update_order(
    booking_id: int,
    action: Literal["checkin", "leave", "extend", "cancel"],
    user: User,
    data: Extension | None = None,
):
    with connection(write=True) as db:
        return change_booking(
            db,
            resolve(db, user["_key"]),
            booking_id,
            action,
            data.minutes if data else 30,
        )


@router.patch("/seats/{code}")
def maintain(code: str, data: Maintenance, user: User):
    with connection(write=True) as db:
        actor = resolve(db, user["_key"])
        if actor["role"] != "admin":
            raise HTTPException(403, "仅管理员可调整座位状态")
        zone_for(code)
        stamp = clock()
        if (
            data.status != "available"
            and db.execute(
                """SELECT 1 FROM bookings WHERE code=?
             AND status IN ('reserved','occupied') AND (date>? OR (date=? AND end>?)) LIMIT 1""",
                (
                    code,
                    stamp.date().isoformat(),
                    stamp.date().isoformat(),
                    stamp.strftime("%H:%M"),
                ),
            ).fetchone()
        ):
            raise HTTPException(409, "该座位仍有有效预约，请先处理订单")
        db.execute("UPDATE seats SET status=? WHERE code=?", (data.status, code))
        return dict(db.execute("SELECT * FROM seats WHERE code=?", (code,)).fetchone())


def overlaps(row, start, end):
    # Include an early check-in, and truncate a completed session at the actual exit.
    left = min(row["start"], row["checked_at"] or row["start"])
    right = row["left_at"] or row["end"]
    return left < end and right > start and left < right


def snapshot(db, user, date=None, start=None, end=None):
    stamp = clock()
    today = stamp.date().isoformat()
    now = stamp.strftime("%H:%M")
    date = today if date is None else date
    parse_date(date)
    if (start is None) != (end is None):
        raise HTTPException(422, "请同时提供开始、结束时间")
    live = start is None and date == today
    if start is None:
        start = max(OPEN, min(now, "22:59")) if live else OPEN
        end = CLOSE
    validate_slot(date, start, end, stamp, historical=True)
    entries = list(
        db.execute(
            BOOKINGS
            + """ WHERE b.date=? AND b.status<>'cancelled'
                      ORDER BY b.start,b.id""",
            (date,),
        )
    )
    busy = {}
    stats = {h: set() for h in range(8, 23, 2)}
    recent = []
    for row in entries:
        status = state(row, stamp)
        if status == "expired":
            continue
        if status in {"occupied", "completed"}:
            recent.append(row)
        for hour, codes in stats.items():
            if overlaps(row, hhmm(hour * 60), hhmm(min(hour + 2, 23) * 60)):
                codes.add(row["code"])
        if status not in {"reserved", "occupied"} or not overlaps(row, start, end):
            continue
        if status == "occupied" or row["code"] not in busy:
            busy[row["code"]] = row
    seats = []
    for seat in db.execute("SELECT * FROM seats ORDER BY code"):
        item = dict(seat)
        row = busy.get(item["code"])
        item["booking"] = present(row, user, stamp) if row else None
        if row:
            item["status"] = state(row, stamp)
        seats.append(item)
    recent.sort(key=lambda r: (r["checked_at"] or r["start"], r["id"]), reverse=True)
    return {
        "date": date,
        "start": start,
        "end": end,
        "live": live,
        "today": today,
        "now": now,
        "seats": seats,
        "slots": [
            {"time": hhmm(h * 60), "count": len(codes)} for h, codes in stats.items()
        ],
        "recent": [present(row, user, stamp) for row in recent[:8]],
    }


@router.get("/seats")
def seats(
    user: Annotated[dict | None, Depends(optional_user)],
    date: str | None = None,
    start: str | None = None,
    end: str | None = None,
):
    with connection() as db:
        db.execute("BEGIN")
        return snapshot(db, user, date, start, end)
