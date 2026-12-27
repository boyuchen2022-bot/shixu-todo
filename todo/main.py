"""ASGI entry point. Run with python -m uvicorn todo.main:app."""
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import RedirectResponse

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
app = FastAPI(title="拾序 · 待办工作台", version="0.1.0")


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/docs")


@app.get("/api/health", tags=["运行状态"], summary="检查服务状态")
def health():
    return {"service": "shixu", "status": "ok"}
