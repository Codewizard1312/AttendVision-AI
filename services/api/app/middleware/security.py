from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import get_settings


class SecurityHeadersAndRequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        t0 = time.perf_counter()
        response: Response = await call_next(request)
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-Ms"] = str(duration_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), geolocation=(self), microphone=()"
        return response


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """Single-process sliding-window rate limiter; use Redis-backed limiter for multi-replica prod."""

    def __init__(self, app):
        super().__init__(app)
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        if not settings.rate_limit_enabled or request.url.path.endswith(("/health", "/ready")):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        is_auth = "/auth/login" in request.url.path
        limit = settings.auth_rate_limit_per_minute if is_auth else settings.rate_limit_requests_per_minute
        bucket_key = f"{client_ip}:{'auth' if is_auth else 'api'}"
        now = time.monotonic()
        window_start = now - 60.0
        q = self._hits[bucket_key]
        while q and q[0] < window_start:
            q.popleft()
        if len(q) >= limit:
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many requests. Please slow down and try again.",
                        "request_id": getattr(request.state, "request_id", None),
                    }
                },
            )
        q.append(now)
        return await call_next(request)
