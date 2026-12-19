from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import init_db
from app.core.logging import configure_logging
from app.middleware.security import InMemoryRateLimitMiddleware, SecurityHeadersAndRequestIDMiddleware
from app.routers import admin, analytics, attendance, auth, biometrics, location, notifications, students, system


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.validate_production_secrets()
    await init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AttendVision AI API",
        version=settings.app_version,
        description="Enterprise college attendance management API with 1:1 facial verification, multi-layer anti-spoofing, geofencing, and strict tenant isolation.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    app.add_middleware(InMemoryRateLimitMiddleware)
    app.add_middleware(SecurityHeadersAndRequestIDMiddleware)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": exc.detail,
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    prefix = settings.api_prefix
    app.include_router(system.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(students.router, prefix=prefix)
    app.include_router(biometrics.router, prefix=prefix)
    app.include_router(attendance.router, prefix=prefix)
    app.include_router(location.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)

    return app


app = create_app()
