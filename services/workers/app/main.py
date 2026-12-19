"""
AttendVision AI — Background Maintenance Worker
Runs periodic jobs:
1. Attendance shortage alert scanning (default < 75%)
2. Expired verification challenge cleanup
3. Retention policy check for data deletion requests
"""
from __future__ import annotations

import asyncio
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

API_DIR = str(Path(__file__).resolve().parents[2] / "api")
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from sqlalchemy import delete, select
from app.core.database import get_session_maker
from app.models.attendance import AttendanceRecord, VerificationChallenge
from app.models.identity import Student
from app.services.analytics import calculate_attendance_stats
from app.services.audit import create_notification

logger = logging.getLogger("attendvision.workers")


async def run_cleanup_expired_challenges() -> int:
    sm = get_session_maker()
    now = datetime.now(timezone.utc)
    async with sm() as db:
        result = await db.execute(
            delete(VerificationChallenge).where(
                VerificationChallenge.expires_at < now,
                VerificationChallenge.consumed_at.is_(None),
            )
        )
        await db.commit()
        return result.rowcount or 0


async def run_shortage_alerts(minimum_percentage: float = 75.0) -> int:
    sm = get_session_maker()
    alerts_sent = 0
    async with sm() as db:
        students = (await db.execute(select(Student).where(Student.status == "active"))).scalars().all()
        for stud in students:
            statuses = list(
                (await db.execute(select(AttendanceRecord.status).where(AttendanceRecord.student_id == stud.id))).scalars().all()
            )
            if not statuses:
                continue
            stats = calculate_attendance_stats(statuses, minimum_percentage=minimum_percentage)
            if stats.is_shortage:
                await create_notification(
                    db,
                    institution_id=stud.institution_id,
                    user_id=stud.user_id,
                    category="shortage_alert",
                    title="Attendance Shortage Alert",
                    body=f"Your overall attendance is {stats.percentage}%. Attend the next {stats.classes_needed_for_target} lecture(s) to reach {minimum_percentage}%.",
                )
                alerts_sent += 1
        await db.commit()
    return alerts_sent


async def run_once() -> dict[str, int]:
    cleaned = await run_cleanup_expired_challenges()
    alerts = await run_shortage_alerts()
    logger.info("Worker cycle complete: cleaned=%s alerts=%s", cleaned, alerts)
    return {"cleaned_challenges": cleaned, "shortage_alerts": alerts}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(asyncio.run(run_once()))
