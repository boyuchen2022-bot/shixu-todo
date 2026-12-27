"""Bounded UTF-8 uploads and owner-scoped data exchange."""

import csv
import io
import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from . import tasks
from .access import current_user, require, resolve
from .db import connection

router = APIRouter(prefix="/api", tags=["数据交换"])
User = Annotated[dict, Depends(current_user)]
MAX_BYTES = 1024 * 1024
FIELDS = tuple(tasks.Todo.model_fields)
ALIASES = {
    "标题": "title",
    "任务": "title",
    "描述": "description",
    "备注": "description",
    "优先级": "priority",
    "截止日期": "due_date",
    "分类": "category",
    "是否完成": "completed",
    "状态": "completed",
}
PRIORITIES = {"高": "high", "中": "medium", "低": "low"}
COMPLETED = {
    "1": True,
    "true": True,
    "是": True,
    "已完成": True,
    "0": False,
    "false": False,
    "否": False,
    "未完成": False,
}


def _escape(value):
    # Escape leading apostrophes too, so the export can be imported losslessly.
    if isinstance(value, str) and value.lstrip().startswith(tuple("'=+-@＝＋－＠")):
        return "'" + value
    return value


def _csv_rows(text):
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    fields = [ALIASES.get(key.strip(), key.strip()) for key in next(reader, [])]
    if (
        "title" not in fields
        or len(set(fields)) != len(fields)
        or set(fields) - set(FIELDS)
    ):
        raise HTTPException(422, "CSV 表头应包含 title（标题），不得有重复或未知列")
    for cells in reader:
        if not cells:
            continue
        if len(cells) != len(fields):
            raise HTTPException(422, f"CSV 第 {reader.line_num} 行的列数与表头不一致")
        row = {}
        for column, cell in zip(fields, cells):
            value = cell.strip()
            if not value:
                continue
            if value.startswith("'") and _escape(value[1:]) == value:
                value = value[1:]
            if column == "priority":
                value = PRIORITIES.get(value, value)
            elif column == "completed":
                value = COMPLETED.get(value.lower(), value)
            row[column] = value
        yield row


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise HTTPException(422, "JSON 对象不能包含重复字段")
    return obj


def _parse(ext, text, limit):
    try:
        if ext == ".json":
            rows = json.loads(text, object_pairs_hook=_unique_object)
            if not isinstance(rows, list):
                raise HTTPException(422, "JSON 顶层应为待办数组")
        else:
            rows = _csv_rows(text)
        items = []
        for number, row in enumerate(rows, 1):
            if number > limit:
                raise HTTPException(413, f"本次最多处理 {limit} 条待办")
            try:
                task = tasks.Todo.model_validate(row)
            except ValidationError:
                raise HTTPException(
                    422, f"第 {number} 条待办的标题或字段无效"
                ) from None
            if (
                task.due_date is not None
                and row["due_date"] != task.due_date.isoformat()
            ):
                raise HTTPException(422, f"第 {number} 条的截止日期应为 YYYY-MM-DD")
            if any(isinstance(v, str) and "\x00" in v for v in row.values()):
                raise HTTPException(422, f"第 {number} 条含有无效字符")
            items.append(task)
    except (csv.Error, ValueError, RecursionError):
        raise HTTPException(422, "无法解析文件，请检查 CSV 或 JSON 格式") from None
    if not items:
        raise HTTPException(422, "文件中没有待办记录")
    return items


async def _read(file, allowed):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in allowed:
        raise HTTPException(415, "仅支持 " + "、".join(allowed) + " 文件")
    raw = await file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "文件不得超过 1 MB")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, "文件应使用 UTF-8 编码") from None
    if not text.strip() or "\x00" in text:
        raise HTTPException(422, "请上传非空的 UTF-8 文本文件")
    return ext, text


async def attachment_text(file: UploadFile) -> str:
    ext, text = await _read(file, (".txt", ".md", ".csv", ".json"))
    if len(text) > 6000:
        raise HTTPException(413, "聊天附件不得超过 6000 字")
    if ext in (".csv", ".json"):
        items = _parse(ext, text, 50)
        rows = []
        for item in items:
            data = item.model_dump(mode="json", exclude_unset=True, exclude_none=True)
            rows.append({k: v for k, v in data.items() if v != ""})
        text = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
        if len(text) > 6000:
            raise HTTPException(413, "附件转换后超过 6000 字，请分批上传")
    return text


def _import(user, ext, text):
    items = _parse(ext, text, 500)
    with connection(write=True) as db:
        require(resolve(db, user["_key"]), "todo:import", "todo:create")
        tasks.insert_many(db, user["id"], items)
    return {"count": len(items)}


@router.post("/import", summary="批量导入 CSV 或 JSON")
async def import_tasks(file: UploadFile, user: User):
    require(user, "todo:import", "todo:create")
    ext, text = await _read(file, (".csv", ".json"))
    return await run_in_threadpool(_import, user, ext, text)


@router.get("/export", summary="导出当前用户的待办")
def export_tasks(user: User, format: Literal["csv", "json"] = "csv"):
    require(user, "todo:export", "todo:read")
    with connection() as db:
        rows = tasks.search(db, user["id"])
    headers = {
        "Content-Disposition": f'attachment; filename="todos.{format}"',
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if format == "json":
        return JSONResponse(
            [{k: row[k] for k in FIELDS} for row in rows], headers=headers
        )
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(FIELDS)
    for row in rows:
        writer.writerow([_escape(row[key]) for key in FIELDS])
    return Response(
        output.getvalue().encode("utf-8-sig"), media_type="text/csv", headers=headers
    )
