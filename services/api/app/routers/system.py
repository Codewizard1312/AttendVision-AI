from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(tags=["system"])


@router.get("/health")
async def health():
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "default_timezone": settings.default_timezone,
    }


@router.get("/ready")
async def ready(db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    vision_status = "unreachable"
    vision_details = None
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{settings.vision_service_url}/ready")
            if resp.status_code == 200:
                vision_status = "ready"
                data = resp.json()
                vision_details = {
                    "face_model_loaded": bool(data.get("face_model_loaded")),
                    "passive_liveness_loaded": bool(data.get("passive_liveness_loaded")),
                    "active_model_version": data.get("active_model_version"),
                }
    except Exception:
        vision_status = "unreachable"

    return {
        "status": "ready" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "vision_service": vision_status,
        "vision_details": vision_details,
        "lightweight_mode": settings.lightweight_mode,
    }


@router.get("/version")
async def version():
    settings = get_settings()
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "api_prefix": settings.api_prefix,
        "environment": settings.app_env,
    }
