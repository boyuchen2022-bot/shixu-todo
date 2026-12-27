"""Hi 自习室助手。模型负责意图分类，座位、时间和订单归属由服务端核验。"""

import json
import re
import secrets
import time
import unicodedata
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, ValidationError

from . import ai, chat, rooms
from .access import User, require, resolve
from .db import connection

router = APIRouter(prefix="/api", tags=["自习助手"])
SEAT = re.compile(r"(?<![A-Za-z])([AB])\s*[-—_]?\s*(\d{1,2})(?!\d)", re.IGNORECASE)
ORDER = re.compile(r"(?:#|订单号?|预约(?:编号|号)?)\s*[:：#]?\s*(\d{1,15})(?!\d)")
DAY = re.compile(
    r"今天|明天|今日|明日|后天|明早|明晚|今晚|今早|\d{4}-\d{1,2}-\d{1,2}|(?:\d{4}年)?\d{1,2}月\d{1,2}[日号]?|[本下这]?(?:星期|周)[一二三四五六日天]"
)
HOUR = r"(?:\d{1,2}|[一二两三四五六七八九十]{1,3})"
PERIOD = r"(?:早上|上午|中午|下午|晚上|傍晚|早|晚)"
CLOCK = re.compile(rf"({PERIOD})?\s*({HOUR})(?::(\d{{2}})|[点时](半|\d{{1,2}}分?)?)")
DURATION = re.compile(rf"({HOUR})\s*(?:个)?小时")
NAMES = {
    "availability": "查空位",
    "my_bookings": "查预约",
    "book": "预约",
    "cancel": "取消预约",
}
STATE = {
    "reserved": "已预约",
    "occupied": "使用中",
    "completed": "已结束",
    "cancelled": "已取消",
    "expired": "已过期",
}


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["查空位", "查预约", "预约", "取消预约"]


def _intent(text):
    """Only the user's own words can enable a write preview."""
    if not (
        SEAT.search(text)
        or re.search(
            r"空位|座位|空座|余座|预约|取消\s*#|预[定订]|订座|退[订座]|订单|靠窗|临窗|静音区?|专注区|开放区|自习室|一楼|二楼",
            text,
        )
    ):
        return None
    if re.search(r"待办|学习任务|学习计划|提醒我|记下", text) and ai._intent(
        text, False
    ) in {"create", "update", "delete"}:
        return None
    if re.search(
        r"不要|别[订约帮]|不必|如果|假设|怎么|如何|改签|续时|延长|取消全部|全部取消|昨[晚天日]|前天|昨天|上周",
        text,
    ):
        return "clarify"
    if re.search(r"取消|退[订座]|撤销", text):
        return (
            "cancel" if not re.search(r"可以|能否|是否|[吗么？?]", text) else "clarify"
        )
    if re.search(
        r"我的预约|我有哪些预约|我的订单|预约记录|订单|我.*(?:约了|预约了|订了)|预约列表|查(?:询|看)?.*预约(?:情况)?$",
        text,
    ):
        return "my_bookings"
    if re.search(
        r"有空|空[位座]|可[约用]|余座|还[能有]|能[否约]|是否|[吗么？?]|查[看询]|找[一找下个]",
        text,
    ):
        return "availability"
    if re.search(r"预约|预[定订]|订座|订[个一]|[约订留].*[ABab]|想坐|占座|预留", text):
        return "book"
    return "availability"


async def _classify(user, message, provider, intent):
    if provider == "auto":
        active = (await chat.status(user))["providers"]
        provider = next(
            key for key in ("cloud", "ollama", "rules") if active[key]["available"]
        )
    if provider == "cloud" and chat.local_only(user):
        raise HTTPException(403, "当前配置仅允许管理员调用云端模型")
    providers = ai._providers()
    if provider not in providers:
        raise HTTPException(422, "请选择有效的模型服务")
    model = providers[provider]["model"]
    if provider != "rules":
        prompt = (
            '你是自习室预约意图分类器，只输出 JSON，例如 {"action":"查空位"}。'
            "询问能否订座、余座或可用性选“查空位”；查询本人现有预约或订单选“查预约”；"
            "请求预订一个具体座位选“预约”；要求退订选“取消预约”。"
        )
        payload = {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": message},
            ],
        }
        try:
            response = await ai.ask_json(
                provider, model, payload, Intent.model_json_schema()
            )
            classified = Intent.model_validate(response)
        except ValidationError:
            raise HTTPException(
                422, "模型返回的操作无效，请明确说明要查询、预约还是取消。"
            ) from None
        except ai.AIError as err:
            raise HTTPException(422, str(err)) from None
        if classified.action != NAMES[intent]:
            raise HTTPException(422, "模型识别和指令不一致，请分开说明一次操作。")
    return {
        "action": intent,
        "provider": provider,
        "model": model,
        "todos": [],
        "seats": [],
        "confirm_token": None,
    }


def _number(text):
    if text.isdigit():
        return int(text)
    text = text.replace("两", "二")

    def digit(value):
        return "零一二三四五六七八九".index(value)

    if "十" in text:
        tens, ones = text.split("十", 1)
        return (digit(tens) if tens else 1) * 10 + (digit(ones) if ones else 0)
    return digit(text)


def _date(raw, today):
    if not raw or raw.startswith("今"):
        return today
    if raw.startswith("明") or raw == "后天":
        return today + timedelta(days=2 if raw == "后天" else 1)
    if "周" in raw or "星期" in raw:
        shift = "一二三四五六日".index(raw[-1].replace("天", "日")) - today.weekday()
        if raw.startswith("下") or shift < 0 and not raw.startswith(("本", "这")):
            shift += 7
        return today + timedelta(days=shift)
    parts = [int(n) for n in re.findall(r"\d+", raw)]
    if len(parts) == 2:
        day = date(today.year, *parts)
        return day if day >= today else date(today.year + 1, *parts)
    return date(*parts)


def _period(text, action):
    """Resolve only explicit user times for bookings. Searches may use the current slot."""
    now = rooms.clock()
    dates = DAY.findall(text)
    if len(dates) > 1:
        raise ValueError
    day = _date(dates[0] if dates else "", now.date())
    clean = SEAT.sub("", DAY.sub("", text)).replace(" ", "")
    clean = (
        re.sub(rf"({HOUR})(?=到|至|[-~])", r"\1点", clean)
        if ":" not in clean
        else clean
    )
    clean = re.sub(rf"((?:到|至|[-~])(?:{PERIOD})?{HOUR})(?![\d点时:])", r"\1点", clean)
    times = []
    pm = "明晚" in text or "今晚" in text
    for match in CLOCK.finditer(clean):
        marker, hour, minute, part = match.groups()
        if marker:
            pm = marker in {"下午", "晚上", "傍晚", "晚", "中午"}
        hh = _number(hour)
        mm = 30 if part == "半" else int(minute or (part or "0").rstrip("分"))
        if pm and hh < 12:
            hh += 12
        if not 0 <= hh <= 23 or not 0 <= mm < 60:
            raise ValueError
        times.append(60 * hh + mm)
    if len(times) == 1 and (duration := DURATION.search(clean)):
        times.append(times[0] + 60 * _number(duration[1]))
    if (
        not times
        and action == "availability"
        and not re.search(r"\d+[:点时]|小时", clean)
    ):
        if "下午" in text:
            times = [14 * 60, 16 * 60]
        elif re.search("晚上|明晚|今晚", text):
            times = [19 * 60, 21 * 60]
        elif re.search("早上|上午|明早", text):
            times = [9 * 60, 11 * 60]
        else:
            start = (
                max(480, 60 * now.hour + 30 * (now.minute // 30))
                if day == now.date()
                else 480
            )
            times = [start, start + 30]
    if action == "availability" and len(times) == 1:
        times.append(times[0] + 30)
    if len(times) != 2 or not 480 <= times[0] < times[1] <= 1380:
        raise ValueError
    return day.isoformat(), rooms.hhmm(times[0]), rooms.hhmm(times[1])


def _describe(row):
    return f"#{row['id']} · {row['code']} · {row['date']} {row['start']}–{row['end']} · {STATE.get(row['status'], row['status'])}"


def _preview(db, user, result, request):
    token = "seat." + secrets.token_urlsafe(32)
    now = time.time()
    db.execute(
        "DELETE FROM confirmations WHERE owner_id=? OR expires<=?", (user["id"], now)
    )
    db.execute(
        "INSERT INTO confirmations VALUES(?,?,?,?)",
        (
            chat.digest("study:" + token),
            user["id"],
            json.dumps({"result": result, "request": request}, ensure_ascii=False),
            now + 300,
        ),
    )
    return {
        **result,
        "confirm_token": token,
        "confirm_label": "确认预约" if result["action"] == "book" else "确认取消",
    }


def _confirm(db, user, token):
    digest = chat.digest("study:" + token)
    row = db.execute(
        "SELECT plan FROM confirmations WHERE digest=? AND owner_id=? AND expires>?",
        (digest, user["id"], time.time()),
    ).fetchone()
    if not row:
        raise HTTPException(409, "确认已过期或已执行，请重新发起操作。")
    data = json.loads(row["plan"])
    result, request = data["result"], data["request"]
    db.execute("DELETE FROM confirmations WHERE digest=?", (digest,))
    if result["action"] == "book":
        booking = rooms.create_booking(db, user, **request)
        title = "预约成功"
    else:
        rows = rooms.my_bookings(db, user)
        booking = next((b for b in rows if b["id"] == request["id"]), None)
        if not booking or any(booking[k] != v for k, v in request.items()):
            raise HTTPException(409, "预约已变化，请重新查看后再取消。")
        booking = rooms.change_booking(db, user, booking["id"], "cancel")
        title = "已取消预约"
    return {**result, "reply": title + "\n" + _describe(booking), "booking": booking}


def _process(db, user, text, result):
    action = result["action"]
    codes = [f"{floor.upper()}-{int(n):02}" for floor, n in SEAT.findall(text)]
    if len(codes) > 1 or (codes and codes[0] not in rooms.ZONES):
        raise HTTPException(422, "请指定一个座位，如 A-03 或 B-12。每层编号为 01–24。")
    if action in ("my_bookings", "cancel"):
        rows = rooms.my_bookings(db, user)
        if action == "my_bookings":
            summary = "\n".join(_describe(b) for b in rows[:8])
            return {
                **result,
                "reply": ("我的预约（最近 8 条）\n" if len(rows) > 8 else "我的预约\n")
                + summary
                if rows
                else "你还没有预约。",
                "seats": list(dict.fromkeys(b["code"] for b in rows[:8])),
            }
        dates = DAY.findall(text)
        if len(dates) > 1:
            raise HTTPException(422, "每次只能取消一条预约。")
        try:
            day = _date(dates[0], rooms.clock().date()).isoformat() if dates else None
        except ValueError:
            raise HTTPException(422, "预约日期无效。") from None
        ids = ORDER.findall(SEAT.sub("", DAY.sub("", text)))
        if re.search(r"全部|所有|批量", text):
            raise HTTPException(422, "每次只可取消一条预约，请提供订单编号。")
        if len(ids) > 1 or not (codes or ids):
            raise HTTPException(422, "请给出一个订单编号，如「取消预约 #12」。")
        matches = [
            b
            for b in rows
            if b["status"] == "reserved"
            and (not day or b["date"] == day)
            and (not codes or b["code"] == codes[0])
            and (not ids or b["id"] == int(ids[0]))
        ]
        if len(matches) != 1:
            raise HTTPException(409, "未找到唯一可取消的本人预约，请核对订单编号。")
        row = matches[0]
        request = {k: row[k] for k in ("id", "code", "status", "date", "start", "end")}
        result.update(
            date=row["date"],
            start=row["start"],
            end=row["end"],
            reply="要取消这条预约吗？\n" + _describe(row),
            seats=[row["code"]],
        )
        return _preview(db, user, result, request)
    try:
        if (
            action == "availability"
            and not DAY.search(text)
            and not CLOCK.search(text)
            and rooms.clock().hour >= 23
        ):
            return {
                **result,
                "reply": "今天已闭店。自习室每日 08:00–23:00 开放，可查询明天的空位。",
            }
        day, start, end = _period(text, action)
    except ValueError:
        raise HTTPException(
            422,
            "请明确日期和起止时间，如「预约明天 14:00 到 16:00 的 A-03」。营业时间 08:00–23:00。",
        ) from None
    result.update(date=day, start=start, end=end)
    available = rooms.available_codes(db, day, start, end)
    zone = next(
        (z for z in rooms.TYPES if z.rstrip("区") in text.replace("靠窗", "临窗")),
        None,
    )
    floor = (
        "A"
        if re.search("一楼|1楼|一层|1层", text)
        else "B"
        if re.search("二楼|2楼|二层|2层", text)
        else ""
    )
    choices = [
        code
        for code in available
        if code.startswith(floor) and (not zone or rooms.zone_for(code) == zone)
    ]
    when = f"{day} {start}–{end}"
    if codes:
        code = codes[0]
        if code not in choices:
            return {
                **result,
                "action": "availability",
                "reply": f"{when}，{code} 不符合条件或已不可约。"
                + ("可改选 " + "、".join(choices[:5]) if choices else ""),
                "seats": choices[:5],
            }
        result.update(seats=codes)
        desc = f"{code} · {rooms.zone_for(code)}\n{when}"
        if action == "book":
            rooms.check_free(
                db,
                code,
                user["id"],
                rooms.validate_slot(day, start, end, rooms.clock()),
            )
            result["reply"] = "请确认预约信息\n" + desc
            return _preview(
                db,
                user,
                result,
                {"code": code, "date": day, "start": start, "end": end},
            )
        return {**result, "reply": desc + " 可预约。"}
    label = {"A": "一楼", "B": "二楼", "": ""}[floor] + (zone or "")
    msg = f"{when}，{label}有 {len(choices)} 个空位。"
    if choices:
        msg += "\n" + "、".join(choices[:8]) + (" 等" if len(choices) > 8 else "")
    if action == "book":
        msg += "\n请在指令中写明一个座位编号。"
    return {**result, "action": "availability", "reply": msg, "seats": choices[:8]}


@router.post("/study-chat")
async def study_chat(
    user: User,
    message: str = Form(..., min_length=1, max_length=1000),
    provider: str = Form("auto", max_length=20),
    file: UploadFile | None = None,
    confirm_token: str | None = Form(None, max_length=100),
):
    require(user, "ai:use")
    text = unicodedata.normalize("NFKC", message).strip()
    intent = _intent(text)
    if confirm_token and confirm_token.startswith("seat."):
        if text != "确认" or file:
            raise HTTPException(409, "请使用原消息的确认按钮。")
        with connection(write=True) as db:
            user = resolve(db, user["_key"])
            require(user, "ai:use")
            return _confirm(db, user, confirm_token)
    if file or confirm_token or not intent:
        result = await chat.chat(user, text, provider, file, confirm_token)
        if result.get("action") != "analyze":
            result["reply"] = result["reply"].replace("待办", "学习任务")
        if result.get("confirm_token"):
            result["confirm_label"] = (
                "确认导入" if result["action"] == "import" else "确认删除"
            )
        return result
    if intent == "clarify":
        return {
            "reply": "可以问「现在有哪些空位」「预约明天 14:00 到 16:00 A-03」「我的预约」或「取消预约 #12」。",
            "action": "clarify",
            "provider": "rules",
            "model": "中文规则",
            "todos": [],
            "seats": [],
            "confirm_token": None,
        }
    result = await _classify(user, text, provider, intent)
    with connection(write=True) as db:
        user = resolve(db, user["_key"])
        require(user, "ai:use")
        if intent in {"book", "cancel"}:
            rooms.require_member(user)
        return _process(db, user, text, result)
