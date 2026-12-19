from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import verify_qr_token
from app.models.attendance import AttendanceSession, LocationVerification, ProximityVerification
from app.models.identity import Student
from app.models.institution import Campus, CampusGeofence, ClassroomBeacon
from app.services.deps import CurrentUserContext, assert_same_tenant, get_current_user, require_roles
from app.services.geofence import evaluate_location_against_geofences

router = APIRouter(tags=["location"])


class GeofenceCreate(BaseModel):
    campus_id: uuid.UUID
    name: str
    geofence_type: str = Field(default="circle", pattern="^(circle|polygon)$")
    center_latitude: float | None = None
    center_longitude: float | None = None
    radius_meters: float | None = Field(default=None, gt=0)
    polygon_coords: list[list[float]] | None = None
    max_accuracy_meters: float = Field(default=100.0, gt=0)


class LocationVerifyRequest(BaseModel):
    attendance_session_id: uuid.UUID | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_meters: float = Field(ge=0)
    captured_at: datetime | None = None
    is_mock_location: bool = False


class ProximityVerifyRequest(BaseModel):
    attendance_session_id: uuid.UUID
    method: str = Field(default="qr", pattern="^(qr|ble)$")
    qr_token: str | None = None
    beacon_uuid: str | None = None
    major: int | None = None
    minor: int | None = None
    rssi: int | None = None


@router.get("/location/campuses")
async def list_campuses(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Campus)
    if not ctx.is_super_admin:
        stmt = stmt.where(Campus.institution_id == ctx.institution_id)
    campuses = (await db.execute(stmt)).scalars().all()
    items = []
    for c in campuses:
        gfs = (
            await db.execute(select(CampusGeofence).where(CampusGeofence.campus_id == c.id))
        ).scalars().all()
        items.append({
            "id": str(c.id),
            "name": c.name,
            "code": c.code,
            "latitude": c.latitude,
            "longitude": c.longitude,
            "geofences": [
                {
                    "id": str(g.id),
                    "name": g.name,
                    "geofence_type": g.geofence_type,
                    "center_latitude": g.center_latitude,
                    "center_longitude": g.center_longitude,
                    "radius_meters": g.radius_meters,
                    "polygon_coords": g.polygon_coords,
                    "max_accuracy_meters": g.max_accuracy_meters,
                    "is_active": g.is_active,
                }
                for g in gfs
            ],
        })
    return {"items": items}


@router.post("/location/geofences")
async def create_geofence(
    payload: GeofenceCreate,
    ctx: CurrentUserContext = Depends(require_roles("college_admin", "super_admin")),
    db: AsyncSession = Depends(get_db),
):
    campus = await db.get(Campus, payload.campus_id)
    if campus is None:
        raise HTTPException(status_code=404, detail="Campus not found")
    assert_same_tenant(ctx, campus.institution_id)
    if payload.geofence_type == "circle":
        if payload.center_latitude is None or payload.center_longitude is None or payload.radius_meters is None:
            raise HTTPException(status_code=422, detail="Circular geofence requires center coords and radius_meters")
    elif not payload.polygon_coords or len(payload.polygon_coords) < 3:
        raise HTTPException(status_code=422, detail="Polygon geofence requires at least 3 vertices")

    gf = CampusGeofence(institution_id=campus.institution_id, **payload.model_dump())
    db.add(gf)
    await db.commit()
    await db.refresh(gf)
    return {"id": str(gf.id), "name": gf.name, "geofence_type": gf.geofence_type}


@router.post("/location/verify")
async def verify_location(
    payload: LocationVerifyRequest,
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    gfs = (
        await db.execute(
            select(CampusGeofence).where(
                CampusGeofence.institution_id == student.institution_id,
                CampusGeofence.is_active.is_(True),
            )
        )
    ).scalars().all()
    prev = (
        await db.execute(
            select(LocationVerification)
            .where(LocationVerification.student_id == student.id)
            .order_by(LocationVerification.captured_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    prev_tuple = (prev.latitude, prev.longitude, prev.captured_at) if prev else None
    captured_at = payload.captured_at or datetime.now(timezone.utc)

    result = evaluate_location_against_geofences(
        latitude=payload.latitude,
        longitude=payload.longitude,
        accuracy_meters=payload.accuracy_meters,
        captured_at=captured_at,
        is_mock_location=payload.is_mock_location,
        geofences=gfs,
        previous_reading=prev_tuple,
    )
    record = LocationVerification(
        institution_id=student.institution_id,
        attendance_session_id=payload.attendance_session_id,
        student_id=student.id,
        geofence_id=uuid.UUID(result.matched_geofence_id) if result.matched_geofence_id else None,
        latitude=payload.latitude,
        longitude=payload.longitude,
        accuracy_meters=payload.accuracy_meters,
        distance_meters=result.distance_meters,
        is_mock_location=payload.is_mock_location,
        risk_flags=result.risk_flags,
        passed=result.passed,
        captured_at=captured_at,
    )
    db.add(record)
    await db.commit()
    return {
        "passed": result.passed,
        "distance_meters": result.distance_meters,
        "matched_geofence_id": result.matched_geofence_id,
        "risk_score": result.risk_score,
        "risk_flags": result.risk_flags,
    }


@router.post("/proximity/verify")
async def verify_proximity(
    payload: ProximityVerifyRequest,
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    session = await db.get(AttendanceSession, payload.attendance_session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Attendance session not found")
    assert_same_tenant(ctx, session.institution_id)

    passed = False
    reason_code = "PROXIMITY_FAILED"
    qr_window = None
    beacon_id = None

    if payload.method == "qr":
        if not payload.qr_token:
            reason_code = "QR_MISSING"
        else:
            passed, reason_code, qr_window = verify_qr_token(
                payload.qr_token,
                expected_session_id=str(session.id),
                expected_institution_id=str(session.institution_id),
                expected_secret_version=session.qr_secret_version,
            )
    else:
        if session.classroom_id and payload.beacon_uuid:
            beacon = (
                await db.execute(
                    select(ClassroomBeacon).where(
                        ClassroomBeacon.classroom_id == session.classroom_id,
                        ClassroomBeacon.beacon_uuid == payload.beacon_uuid,
                        ClassroomBeacon.is_active.is_(True),
                    )
                )
            ).scalar_one_or_none()
            if beacon is None:
                reason_code = "BEACON_NOT_REGISTERED"
            elif payload.rssi is not None and payload.rssi >= beacon.rssi_threshold:
                passed = True
                reason_code = "BLE_VALID"
                beacon_id = beacon.id
            else:
                reason_code = "BLE_SIGNAL_TOO_WEAK"
                beacon_id = beacon.id
        else:
            reason_code = "BLE_DATA_MISSING"

    pv = ProximityVerification(
        institution_id=student.institution_id,
        attendance_session_id=session.id,
        student_id=student.id,
        method=payload.method,
        qr_window=qr_window,
        beacon_id=beacon_id,
        rssi=payload.rssi,
        passed=passed,
        reason_code=reason_code,
    )
    db.add(pv)
    await db.commit()
    return {"passed": passed, "method": payload.method, "reason_code": reason_code}
