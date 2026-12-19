from __future__ import annotations

import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import redact_value
from app.models.platform import AuditLog, Notification, SecurityEvent


async def log_audit(
    db: AsyncSession,
    action: str,
    entity_type: str,
    actor_user_id: uuid.UUID | None = None,
    institution_id: uuid.UUID | None = None,
    entity_id: str | None = None,
    request_id: str | None = None,
    details: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        institution_id=institution_id,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        request_id=request_id,
        details=redact_value(details) if details else None,
    )
    db.add(entry)
    return entry


async def log_security_event(
    db: AsyncSession,
    event_type: str,
    description: str,
    severity: str = "medium",
    institution_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    request_id: str | None = None,
    metadata: dict | None = None,
) -> SecurityEvent:
    event = SecurityEvent(
        institution_id=institution_id,
        user_id=user_id,
        event_type=event_type,
        severity=severity,
        description=description[:500],
        request_id=request_id,
        metadata_json=redact_value(metadata) if metadata else None,
    )
    db.add(event)
    return event


async def create_notification(
    db: AsyncSession,
    institution_id: uuid.UUID,
    user_id: uuid.UUID,
    category: str,
    title: str,
    body: str,
    metadata: dict | None = None,
) -> Notification:
    note = Notification(
        institution_id=institution_id,
        user_id=user_id,
        category=category,
        title=title[:200],
        body=body[:500],
        metadata_json=redact_value(metadata) if metadata else None,
    )
    db.add(note)
    return note
