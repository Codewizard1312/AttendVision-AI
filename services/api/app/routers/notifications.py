from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.platform import Notification, NotificationPreference
from app.services.deps import CurrentUserContext, get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


class PreferencesUpdate(BaseModel):
    push_enabled: bool = True
    email_enabled: bool = True
    session_alerts: bool = True
    shortage_alerts: bool = True
    security_alerts: bool = True


@router.get("")
async def list_notifications(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Notification)
            .where(Notification.user_id == ctx.user.id)
            .order_by(Notification.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(n.id),
                "category": n.category,
                "title": n.title,
                "body": n.body,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
        "unread_count": sum(1 for n in rows if not n.is_read),
    }


@router.post("/{notification_id}/read")
async def mark_read(
    notification_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    n = await db.get(Notification, notification_id)
    if n is None or n.user_id != ctx.user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    n.read_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": str(n.id), "is_read": True}


@router.get("/preferences")
async def get_preferences(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pref = (
        await db.execute(select(NotificationPreference).where(NotificationPreference.user_id == ctx.user.id))
    ).scalar_one_or_none()
    if pref is None:
        return PreferencesUpdate().model_dump()
    return {
        "push_enabled": pref.push_enabled,
        "email_enabled": pref.email_enabled,
        "session_alerts": pref.session_alerts,
        "shortage_alerts": pref.shortage_alerts,
        "security_alerts": pref.security_alerts,
    }


@router.put("/preferences")
async def update_preferences(
    payload: PreferencesUpdate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if ctx.institution_id is None:
        raise HTTPException(status_code=400, detail="User has no institution context")
    pref = (
        await db.execute(select(NotificationPreference).where(NotificationPreference.user_id == ctx.user.id))
    ).scalar_one_or_none()
    if pref is None:
        pref = NotificationPreference(institution_id=ctx.institution_id, user_id=ctx.user.id, **payload.model_dump())
        db.add(pref)
    else:
        for k, v in payload.model_dump().items():
            setattr(pref, k, v)
    await db.commit()
    return payload.model_dump()
