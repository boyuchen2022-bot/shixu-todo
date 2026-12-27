"""Bound request sizes before form parsing and limit expensive requests in one worker."""

import os
from collections import deque
from time import monotonic

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

LIMITS = {"/api/auth/register": 10, "/api/auth/login": 30, "/api/chat": 20, "/api/study-chat": 20}


class Guard:
    def __init__(self, app):
        self.app = app
        self.recent = {}

    def busy(self, scope):
        path = scope["path"].rstrip("/")
        if path not in LIMITS or os.getenv("TODO_RATE_LIMIT", "1") != "1":
            return False
        # No client-supplied forwarding headers. A local tunnel shares a single budget.
        host = (scope.get("client") or ("local", 0))[0]
        now = monotonic()
        if len(self.recent) > 4096:
            self.recent = {
                k: q for k, q in self.recent.items() if q and q[-1] > now - 60
            }
        events = self.recent.setdefault((host, path), deque())
        while events and events[0] <= now - 60:
            events.popleft()
        if len(events) >= LIMITS[path]:
            return True
        events.append(now)
        return False

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]

        async def safe_send(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                if path.startswith("/api/"):
                    headers["Cache-Control"] = "no-store"
                elif path == "/":
                    headers["Content-Security-Policy"] = (
                        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
                    )
            await send(message)

        if scope["method"] not in ("POST", "PUT", "PATCH", "DELETE"):
            return await self.app(scope, receive, safe_send)
        if self.busy(scope):
            response = JSONResponse(
                {"detail": "请求频繁，请稍后重试"}, 429, headers={"Retry-After": "60"}
            )
            return await response(scope, receive, safe_send)
        limit = 1114112 if path.rstrip("/") in ("/api/import", "/api/chat", "/api/study-chat") else 32768
        size = Headers(scope=scope).get("content-length", "0")
        body = bytearray()
        if size.isdigit() and len(size) < 12 and int(size) <= limit:
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return
                body.extend(event.get("body", b""))
                if len(body) > limit:
                    break
                if not event.get("more_body"):
                    consumed = False

                    async def replay():
                        nonlocal consumed
                        if consumed:
                            return await receive()
                        consumed = True
                        return {
                            "type": "http.request",
                            "body": bytes(body),
                            "more_body": False,
                        }

                    return await self.app(scope, replay, safe_send)
        return await JSONResponse({"detail": "请求过大，请拆分后再试"}, 413)(
            scope, receive, safe_send
        )
