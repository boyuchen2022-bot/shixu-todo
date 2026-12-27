FROM python:3.11-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TODO_DB=/app/data/todo.sqlite3
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && mkdir -p /app/data && chown 10001:10001 /app/data
COPY todo/ ./todo/

FROM base AS checks
COPY requirements-dev.txt ./
RUN python -m pip install --no-cache-dir -r requirements-dev.txt
COPY tests/ ./tests/
USER 10001:10001
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS runtime
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import json,sys,urllib.request as u; r=u.urlopen('http://127.0.0.1:8000/api/health',timeout=3); d=json.load(r); sys.exit(r.status!=200 or d['status']!='ok' or d['database']!='ok')"]
CMD ["python", "-m", "uvicorn", "todo.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
