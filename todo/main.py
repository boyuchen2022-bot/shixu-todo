"""ASGI entry point. Run with python -m uvicorn todo.main:app."""

from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import access, chat, db, files, rooms, study_ai, tasks
from .guard import Guard

load_dotenv(db.ROOT / ".env")
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app):
    db.initialize()
    rooms.initialize()
    yield


app = FastAPI(title="Hi 自习室 · 选座与预约", version="2.0.0", lifespan=lifespan)
app.add_middleware(Guard)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.include_router(rooms.router)
app.include_router(study_ai.router)
app.include_router(tasks.router)
app.include_router(chat.router)
app.include_router(access.router)
app.include_router(files.router)


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, error: RequestValidationError):
    # Do not echo submitted secrets or uploaded data.
    key = str(error.errors()[0]["loc"][-1])
    return JSONResponse({"detail": f"请检查输入的格式与长度（{key}）"}, 422)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/health", tags=["运行状态"], summary="检查服务与数据库状态")
def health():
    with db.connection() as conn:
        conn.execute("SELECT 1 FROM seats LIMIT 1")
    return {"service": "hi-study", "status": "ok", "database": "ok"}
