from __future__ import annotations

import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import decrypt_biometric_embedding, generate_nonce, sign_qr_token, verify_qr_token
from app.models.academic import CourseOffering, FacultyAssignment, StudentEnrollment, Subject
from app.models.attendance import (
    AttendanceCorrection, AttendancePolicy, AttendanceRecord, AttendanceSession,
    LocationVerification, ManualOverride, ProximityVerification,
    VerificationAttempt, VerificationChallenge,
)
from app.models.identity import BiometricTemplate, Faculty, Student, User
from app.models.institution import CampusGeofence, Classroom
from app.services.audit import create_notification, log_audit, log_security_event
from app.services.deps import CurrentUserContext, assert_same_tenant, get_current_user, require_roles
from app.services.geofence import evaluate_location_against_geofences

router = APIRouter(prefix="/attendance", tags=["attendance"])
STANDARD_CHALLENGES = ["blink", "turn_left", "turn_right"]


def _generate_active_steps(accessible: bool = False) -> list[str]:
    if accessible:
        return ["hold_neutral", "subtle_nod"]
    return secrets.SystemRandom().sample(STANDARD_CHALLENGES, k=2) + ["neutral"]


class SessionCreate(BaseModel):
    course_offering_id: uuid.UUID
    classroom_id: uuid.UUID | None = None
    lecture_date: date | None = None
    duration_minutes: int = Field(default=60, ge=5, le=240)
    attendance_window_minutes: int = Field(default=15, ge=2, le=120)
    late_after_minutes: int = Field(default=10, ge=1, le=60)
    qr_interval_seconds: int = Field(default=30, ge=15, le=120)
    required_methods: list[str] = Field(default_factory=lambda: ["face", "liveness", "gps", "qr"])
    start_immediately: bool = True
    notes: str | None = None


class ChallengeCreate(BaseModel):
    attendance_session_id: uuid.UUID
    accessible_alternative: bool = False


class ChallengeObservation(BaseModel):
    step: str
    ear_min: float | None = None
    yaw_degrees: float | None = None
    pitch_degrees: float | None = None
    timestamp_ms: int | None = None


class UnifiedVerifyRequest(BaseModel):
    attendance_session_id: uuid.UUID
    challenge_id: uuid.UUID
    nonce: str
    qr_token: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    accuracy_meters: float | None = Field(default=None, ge=0)
    location_captured_at: datetime | None = None
    is_mock_location: bool = False
    frames_base64: list[str] = Field(default_factory=list, max_length=10)
    challenge_observations: list[ChallengeObservation] = Field(default_factory=list)
    device_risk_score: float = Field(default=0.0, ge=0.0, le=1.0)
    non_biometric_fallback: bool = False


class ManualOverrideRequest(BaseModel):
    attendance_session_id: uuid.UUID
    student_id: uuid.UUID
    new_status: str = Field(pattern="^(present|absent|late|excused|rejected)$")
    reason: str = Field(min_length=5, max_length=500)


class CorrectionReviewRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    review_notes: str | None = None


async def _ensure_faculty_owns_offering(db: AsyncSession, ctx: CurrentUserContext, offering_id: uuid.UUID) -> Faculty | None:
    if ctx.has_role("college_admin", "super_admin", "hod"):
        return (await db.execute(select(Faculty).where(Faculty.user_id == ctx.user.id))).scalar_one_or_none()
    fac = (await db.execute(select(Faculty).where(Faculty.user_id == ctx.user.id))).scalar_one_or_none()
    if fac is None:
        raise HTTPException(status_code=403, detail="Faculty profile required")
    assign = (await db.execute(select(FacultyAssignment).where(
        FacultyAssignment.faculty_id == fac.id, FacultyAssignment.course_offering_id == offering_id
    ))).scalar_one_or_none()
    if assign is None:
        raise HTTPException(status_code=403, detail="Faculty is not assigned to this course offering")
    return fac


@router.post("/sessions")
async def create_session(payload: SessionCreate, ctx: CurrentUserContext = Depends(require_roles("faculty", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    offering = await db.get(CourseOffering, payload.course_offering_id)
    if offering is None:
        raise HTTPException(status_code=404, detail="Course offering not found")
    assert_same_tenant(ctx, offering.institution_id)
    fac = await _ensure_faculty_owns_offering(db, ctx, offering.id)
    if fac is None:
        fa = (await db.execute(select(FacultyAssignment).where(FacultyAssignment.course_offering_id == offering.id).limit(1))).scalar_one_or_none()
        if fa is None:
            raise HTTPException(status_code=400, detail="No faculty assigned to course offering")
        fac = await db.get(Faculty, fa.faculty_id)
    now = datetime.now(timezone.utc)
    policy = (await db.execute(select(AttendancePolicy).where(
        AttendancePolicy.institution_id == offering.institution_id, AttendancePolicy.is_default.is_(True)
    ).limit(1))).scalar_one_or_none()
    session = AttendanceSession(
        institution_id=offering.institution_id, course_offering_id=offering.id, faculty_id=fac.id,
        classroom_id=payload.classroom_id or offering.classroom_id, policy_id=policy.id if policy else None,
        lecture_date=payload.lecture_date or now.date(), lecture_start_time=now, opening_time=now,
        closing_time=now + timedelta(minutes=payload.attendance_window_minutes),
        late_after_minutes=payload.late_after_minutes,
        status="active" if payload.start_immediately else "scheduled",
        required_methods=payload.required_methods, qr_interval_seconds=payload.qr_interval_seconds,
        notes=payload.notes,
    )
    db.add(session)
    await db.flush()
    await log_audit(db, action="ATTENDANCE_SESSION_CREATED", entity_type="attendance_session", actor_user_id=ctx.user.id, institution_id=offering.institution_id, entity_id=str(session.id))
    await db.commit()
    await db.refresh(session)
    return {"id": str(session.id), "status": session.status, "opening_time": session.opening_time.isoformat(), "closing_time": session.closing_time.isoformat(), "qr_interval_seconds": session.qr_interval_seconds, "required_methods": session.required_methods}


@router.get("/sessions/active")
async def list_active_sessions(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    stmt = (
        select(AttendanceSession, CourseOffering, Subject, Classroom)
        .join(CourseOffering, AttendanceSession.course_offering_id == CourseOffering.id)
        .join(Subject, CourseOffering.subject_id == Subject.id)
        .outerjoin(Classroom, AttendanceSession.classroom_id == Classroom.id)
        .where(AttendanceSession.status == "active")
    )
    if not ctx.is_super_admin:
        stmt = stmt.where(AttendanceSession.institution_id == ctx.institution_id)
    if ctx.has_role("student") and not ctx.has_role("faculty", "college_admin", "hod", "super_admin"):
        student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
        if student is None:
            return {"items": []}
        stmt = stmt.join(StudentEnrollment, (StudentEnrollment.course_offering_id == CourseOffering.id) & (StudentEnrollment.student_id == student.id))
    elif ctx.has_role("faculty") and not ctx.has_role("college_admin", "hod", "super_admin"):
        fac = (await db.execute(select(Faculty).where(Faculty.user_id == ctx.user.id))).scalar_one_or_none()
        if fac is None:
            return {"items": []}
        stmt = stmt.where(AttendanceSession.faculty_id == fac.id)
    rows = (await db.execute(stmt.order_by(AttendanceSession.opening_time.desc()))).all()
    return {"items": [{"id": str(s.id), "course_offering_id": str(off.id), "subject_code": sub.code, "subject_name": sub.name, "classroom": room.code if room else None, "lecture_date": s.lecture_date.isoformat(), "opening_time": s.opening_time.isoformat(), "closing_time": s.closing_time.isoformat(), "late_after_minutes": s.late_after_minutes, "status": s.status, "required_methods": s.required_methods} for s, off, sub, room in rows]}


async def _transition(session_id: uuid.UUID, new_status: str, ctx: CurrentUserContext, db: AsyncSession):
    session = await db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    assert_same_tenant(ctx, session.institution_id)
    await _ensure_faculty_owns_offering(db, ctx, session.course_offering_id)
    session.status = new_status
    if new_status == "closed":
        session.closing_time = datetime.now(timezone.utc)
    await log_audit(db, action=f"SESSION_{new_status.upper()}", entity_type="attendance_session", actor_user_id=ctx.user.id, institution_id=session.institution_id, entity_id=str(session.id))
    await db.commit()
    return {"id": str(session.id), "status": session.status}


@router.post("/sessions/{session_id}/start")
async def start_session(session_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_roles("faculty", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    return await _transition(session_id, "active", ctx, db)


@router.post("/sessions/{session_id}/pause")
async def pause_session(session_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_roles("faculty", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    return await _transition(session_id, "paused", ctx, db)


@router.post("/sessions/{session_id}/close")
async def close_session(session_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_roles("faculty", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    return await _transition(session_id, "closed", ctx, db)


@router.get("/sessions/{session_id}/qr")
async def get_rotating_qr(session_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_roles("faculty", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    session = await db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    assert_same_tenant(ctx, session.institution_id)
    await _ensure_faculty_owns_offering(db, ctx, session.course_offering_id)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="QR challenge is only available for active sessions")
    token, window, expires_at = sign_qr_token(str(session.id), str(session.institution_id), session.qr_secret_version, session.qr_interval_seconds)
    return {"session_id": str(session.id), "qr_token": token, "window": window, "interval_seconds": session.qr_interval_seconds, "expires_at": expires_at.isoformat()}


@router.post("/challenges")
async def create_challenge(payload: ChallengeCreate, ctx: CurrentUserContext = Depends(require_roles("student")), db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    session = await db.get(AttendanceSession, payload.attendance_session_id)
    if session is None or session.institution_id != student.institution_id:
        raise HTTPException(status_code=404, detail="Attendance session not found")
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Attendance session is not active")
    enrolled = (await db.execute(select(StudentEnrollment).where(
        StudentEnrollment.student_id == student.id, StudentEnrollment.course_offering_id == session.course_offering_id
    ))).scalar_one_or_none()
    if enrolled is None:
        raise HTTPException(status_code=403, detail="Student is not enrolled in this class")
    nonce = generate_nonce(32)
    steps = _generate_active_steps(accessible=payload.accessible_alternative)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.challenge_ttl_seconds)
    challenge = VerificationChallenge(
        institution_id=student.institution_id, attendance_session_id=session.id, student_id=student.id,
        nonce=nonce, challenge_steps=steps, accessible_alternative=payload.accessible_alternative, expires_at=expires_at,
    )
    db.add(challenge)
    await db.commit()
    await db.refresh(challenge)
    return {"challenge_id": str(challenge.id), "nonce": nonce, "challenge_steps": steps, "accessible_alternative": payload.accessible_alternative, "expires_at": expires_at.isoformat()}


@router.post("/verify")
async def verify_attendance(
    payload: UnifiedVerifyRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    now = datetime.now(timezone.utc)
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    if idempotency_key:
        prev = (await db.execute(select(VerificationAttempt).where(VerificationAttempt.idempotency_key == idempotency_key))).scalar_one_or_none()
        if prev is not None:
            return {"idempotent_replay": True, "decision": prev.decision, "reason_codes": prev.reason_codes, "risk_score": prev.risk_score}
    session = await db.get(AttendanceSession, payload.attendance_session_id)
    if session is None or session.institution_id != student.institution_id:
        raise HTTPException(status_code=404, detail="Attendance session not found")
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Attendance session is not active")
    enrolled = (await db.execute(select(StudentEnrollment).where(
        StudentEnrollment.student_id == student.id, StudentEnrollment.course_offering_id == session.course_offering_id
    ))).scalar_one_or_none()
    if enrolled is None:
        raise HTTPException(status_code=403, detail="Student is not enrolled in this class")
    existing = (await db.execute(select(AttendanceRecord).where(
        AttendanceRecord.student_id == student.id, AttendanceRecord.attendance_session_id == session.id
    ))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="Attendance already recorded for this session")
    challenge = await db.get(VerificationChallenge, payload.challenge_id)
    if challenge is None or challenge.student_id != student.id or challenge.attendance_session_id != session.id or challenge.nonce != payload.nonce:
        await log_security_event(db, "CHALLENGE_INVALID", "Invalid challenge/nonce submitted", severity="high", institution_id=student.institution_id, user_id=ctx.user.id, request_id=ctx.request_id)
        await db.commit()
        raise HTTPException(status_code=400, detail="Invalid verification challenge")
    if challenge.consumed_at is not None:
        await log_security_event(db, "CHALLENGE_REPLAY", "Reused verification challenge rejected", severity="high", institution_id=student.institution_id, user_id=ctx.user.id, request_id=ctx.request_id)
        await db.commit()
        raise HTTPException(status_code=409, detail="Verification challenge already consumed (replay rejected)")
    exp = challenge.expires_at if challenge.expires_at.tzinfo else challenge.expires_at.replace(tzinfo=timezone.utc)
    if now > exp:
        raise HTTPException(status_code=400, detail="Verification challenge expired")
    challenge.consumed_at = now

    reason_codes: list[str] = []
    risk_score = payload.device_risk_score * 0.4
    required = set(session.required_methods or [])

    location_passed = True
    if "gps" in required:
        if payload.latitude is None or payload.longitude is None or payload.accuracy_meters is None:
            location_passed = False
            reason_codes.append("LOCATION_MISSING")
            risk_score += 0.35
        else:
            gfs = (await db.execute(select(CampusGeofence).where(CampusGeofence.institution_id == student.institution_id, CampusGeofence.is_active.is_(True)))).scalars().all()
            loc_res = evaluate_location_against_geofences(payload.latitude, payload.longitude, payload.accuracy_meters, payload.location_captured_at or now, payload.is_mock_location, gfs)
            location_passed = loc_res.passed
            risk_score += loc_res.risk_score * 0.4
            reason_codes.extend(loc_res.risk_flags)
            db.add(LocationVerification(
                institution_id=student.institution_id, attendance_session_id=session.id, student_id=student.id,
                geofence_id=uuid.UUID(loc_res.matched_geofence_id) if loc_res.matched_geofence_id else None,
                latitude=payload.latitude, longitude=payload.longitude, accuracy_meters=payload.accuracy_meters,
                distance_meters=loc_res.distance_meters, is_mock_location=payload.is_mock_location,
                risk_flags=loc_res.risk_flags, passed=loc_res.passed, captured_at=payload.location_captured_at or now,
            ))

    proximity_passed = True
    if "qr" in required:
        if not payload.qr_token:
            proximity_passed = False
            reason_codes.append("QR_MISSING")
            risk_score += 0.35
        else:
            qr_ok, qr_code, qr_win = verify_qr_token(payload.qr_token, str(session.id), str(session.institution_id), session.qr_secret_version)
            proximity_passed = qr_ok
            if not qr_ok:
                reason_codes.append(qr_code)
                risk_score += 0.35
            db.add(ProximityVerification(institution_id=student.institution_id, attendance_session_id=session.id, student_id=student.id, method="qr", qr_window=qr_win, passed=qr_ok, reason_code=qr_code))

    face_score = passive_score = latency_ms = None
    model_ver = None
    identity_passed = passive_passed = active_passed = False
    vision_unavailable = False
    bio_required = ("face" in required or "liveness" in required)

    if payload.non_biometric_fallback and student.non_biometric_approved:
        reason_codes.append("NON_BIOMETRIC_FALLBACK_PENDING_REVIEW")
    elif bio_required:
        active_tpl = (await db.execute(select(BiometricTemplate).where(BiometricTemplate.student_id == student.id, BiometricTemplate.is_active.is_(True)).order_by(BiometricTemplate.created_at.desc()).limit(1))).scalar_one_or_none()
        if active_tpl is None:
            reason_codes.append("BIOMETRIC_NOT_ENROLLED")
            risk_score += 0.3
        elif not payload.frames_base64:
            reason_codes.append("CAPTURE_FRAMES_MISSING")
            risk_score += 0.3
        else:
            try:
                expected_emb = decrypt_biometric_embedding(active_tpl.encrypted_embedding)
                async with httpx.AsyncClient(timeout=settings.vision_timeout_seconds) as client:
                    resp = await client.post(
                        f"{settings.vision_service_url}/internal/v1/verify",
                        headers={"X-Internal-API-Key": settings.vision_internal_api_key},
                        json={"frames_base64": payload.frames_base64, "expected_embedding": expected_emb, "expected_challenge_steps": challenge.challenge_steps, "challenge_observations": [o.model_dump() for o in payload.challenge_observations], "match_threshold": settings.vision_match_threshold},
                    )
                    vdata = resp.json()
                identity_passed = bool(vdata.get("identity_passed"))
                passive_passed = bool(vdata.get("passive_liveness_passed"))
                active_passed = bool(vdata.get("active_liveness_passed"))
                face_score = vdata.get("face_match_score")
                passive_score = vdata.get("passive_liveness_score")
                model_ver = vdata.get("model_version")
                latency_ms = vdata.get("latency_ms")
                reason_codes.extend(vdata.get("reason_codes", []))
            except Exception:
                vision_unavailable = True
                reason_codes.append("VISION_SERVICE_UNAVAILABLE")
    else:
        identity_passed = passive_passed = active_passed = True

    risk_score = min(1.0, round(risk_score, 3))
    policy = await db.get(AttendancePolicy, session.policy_id) if session.policy_id else None
    max_risk = policy.max_risk_score_auto_approve if policy else 0.35
    opening = session.opening_time if session.opening_time.tzinfo else session.opening_time.replace(tzinfo=timezone.utc)
    is_late = (now - opening) > timedelta(minutes=session.late_after_minutes)
    bio_ok = (not bio_required) or (identity_passed and passive_passed and active_passed)

    if payload.non_biometric_fallback and student.non_biometric_approved and location_passed and proximity_passed:
        decision, record_status, ver_method = "pending_review", "pending_review", "non_biometric_fallback"
    elif vision_unavailable and location_passed and proximity_passed:
        decision, record_status, ver_method = "pending_review", "pending_review", "manual_review_vision_down"
    elif bio_ok and location_passed and proximity_passed and risk_score <= max_risk:
        decision = "late" if is_late else "approved"
        record_status = "late" if is_late else "present"
        ver_method = "biometric_multilayer"
    elif location_passed and proximity_passed and risk_score > max_risk:
        decision, record_status, ver_method = "pending_review", "pending_review", "flagged_review"
    else:
        decision, record_status, ver_method = "rejected", "rejected", "biometric_multilayer"

    db.add(VerificationAttempt(
        institution_id=student.institution_id, attendance_session_id=session.id, student_id=student.id,
        challenge_id=challenge.id, idempotency_key=idempotency_key, decision=decision,
        face_match_score=face_score, passive_liveness_score=passive_score,
        active_liveness_passed=active_passed if bio_required else None,
        location_passed=location_passed, proximity_passed=proximity_passed,
        risk_score=risk_score, reason_codes=sorted(set(reason_codes)),
        model_version=model_ver, latency_ms=latency_ms,
    ))
    if decision in ("approved", "late", "pending_review"):
        db.add(AttendanceRecord(
            institution_id=student.institution_id, attendance_session_id=session.id, student_id=student.id,
            status=record_status, verification_method=ver_method, confidence_score=face_score,
            liveness_score=passive_score, risk_score=risk_score, marked_at=now,
            remarks=",".join(sorted(set(reason_codes)))[:450] if reason_codes else None,
        ))
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            raise HTTPException(status_code=409, detail="Attendance already recorded concurrently")
        await create_notification(db, student.institution_id, ctx.user.id, "attendance_marked", "Attendance Update", f"Status for {session.lecture_date}: {record_status}.")
    elif "MOCK_LOCATION_INDICATOR" in reason_codes or risk_score >= 0.6:
        await log_security_event(db, "SUSPICIOUS_ATTENDANCE_ATTEMPT", f"Rejected: {','.join(sorted(set(reason_codes)))}", severity="high", institution_id=student.institution_id, user_id=ctx.user.id, request_id=ctx.request_id)
    await db.commit()
    return {"decision": decision, "status": record_status, "risk_score": risk_score, "location_passed": location_passed, "proximity_passed": proximity_passed, "identity_passed": identity_passed, "passive_liveness_passed": passive_passed, "active_liveness_passed": active_passed, "reason_codes": sorted(set(reason_codes)), "marked_at": now.isoformat()}


@router.get("/sessions/{session_id}/records")
async def get_session_records(session_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_roles("faculty", "hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    session = await db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    assert_same_tenant(ctx, session.institution_id)
    if ctx.has_role("faculty") and not ctx.has_role("hod", "college_admin", "super_admin"):
        await _ensure_faculty_owns_offering(db, ctx, session.course_offering_id)
    rows = (await db.execute(select(AttendanceRecord, Student, User).join(Student, AttendanceRecord.student_id == Student.id).join(User, Student.user_id == User.id).where(AttendanceRecord.attendance_session_id == session.id).order_by(Student.roll_number))).all()
    counts = {"present": 0, "late": 0, "absent": 0, "excused": 0, "pending_review": 0, "rejected": 0}
    items = []
    for rec, stud, user in rows:
        counts[rec.status] = counts.get(rec.status, 0) + 1
        items.append({"id": str(rec.id), "student_id": str(stud.id), "roll_number": stud.roll_number, "student_name": user.full_name, "status": rec.status, "verification_method": rec.verification_method, "risk_score": rec.risk_score, "marked_at": rec.marked_at.isoformat(), "remarks": rec.remarks})
    return {"session_id": str(session.id), "counts": counts, "items": items}


@router.get("/sessions/{session_id}/attempts")
async def get_session_attempts(session_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_roles("faculty", "hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    session = await db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    assert_same_tenant(ctx, session.institution_id)
    rows = (await db.execute(select(VerificationAttempt, Student, User).join(Student, VerificationAttempt.student_id == Student.id).join(User, Student.user_id == User.id).where(VerificationAttempt.attendance_session_id == session.id).order_by(VerificationAttempt.created_at.desc()))).all()
    return {"items": [{"id": str(a.id), "roll_number": s.roll_number, "student_name": u.full_name, "decision": a.decision, "risk_score": a.risk_score, "location_passed": a.location_passed, "proximity_passed": a.proximity_passed, "reason_codes": a.reason_codes, "created_at": a.created_at.isoformat()} for a, s, u in rows]}


@router.post("/manual-override")
async def manual_override(payload: ManualOverrideRequest, ctx: CurrentUserContext = Depends(require_roles("faculty", "hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    session = await db.get(AttendanceSession, payload.attendance_session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    assert_same_tenant(ctx, session.institution_id)
    if ctx.has_role("faculty") and not ctx.has_role("hod", "college_admin", "super_admin"):
        await _ensure_faculty_owns_offering(db, ctx, session.course_offering_id)
    student = await db.get(Student, payload.student_id)
    if student is None or student.institution_id != session.institution_id:
        raise HTTPException(status_code=404, detail="Student not found in this institution")
    rec = (await db.execute(select(AttendanceRecord).where(AttendanceRecord.attendance_session_id == session.id, AttendanceRecord.student_id == student.id))).scalar_one_or_none()
    prev_status = rec.status if rec else None
    if rec is None:
        rec = AttendanceRecord(institution_id=session.institution_id, attendance_session_id=session.id, student_id=student.id, status=payload.new_status, verification_method="manual_override", risk_score=0.0, remarks=payload.reason)
        db.add(rec)
        await db.flush()
    else:
        rec.status = payload.new_status
        rec.verification_method = "manual_override"
        rec.remarks = payload.reason
    ov = ManualOverride(institution_id=session.institution_id, attendance_record_id=rec.id, actor_user_id=ctx.user.id, previous_status=prev_status, new_status=payload.new_status, reason=payload.reason)
    db.add(ov)
    await log_audit(db, "ATTENDANCE_MANUAL_OVERRIDE", "attendance_record", actor_user_id=ctx.user.id, institution_id=session.institution_id, entity_id=str(rec.id), details={"previous_status": prev_status, "new_status": payload.new_status, "reason": payload.reason})
    await db.commit()
    return {"record_id": str(rec.id), "previous_status": prev_status, "new_status": payload.new_status, "override_id": str(ov.id)}


@router.post("/corrections/{correction_id}/review")
async def review_correction(correction_id: uuid.UUID, payload: CorrectionReviewRequest, ctx: CurrentUserContext = Depends(require_roles("faculty", "hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    corr = await db.get(AttendanceCorrection, correction_id)
    if corr is None:
        raise HTTPException(status_code=404, detail="Correction request not found")
    assert_same_tenant(ctx, corr.institution_id)
    corr.status = payload.decision
    corr.reviewed_by_id = ctx.user.id
    corr.review_notes = payload.review_notes
    corr.reviewed_at = datetime.now(timezone.utc)
    if payload.decision == "approved":
        rec = (await db.execute(select(AttendanceRecord).where(AttendanceRecord.student_id == corr.student_id, AttendanceRecord.attendance_session_id == corr.attendance_session_id))).scalar_one_or_none()
        if rec is None:
            db.add(AttendanceRecord(institution_id=corr.institution_id, attendance_session_id=corr.attendance_session_id, student_id=corr.student_id, status=corr.requested_status, verification_method="correction_approved", remarks=payload.review_notes or corr.reason))
        else:
            rec.status = corr.requested_status
            rec.remarks = payload.review_notes or corr.reason
    stud = await db.get(Student, corr.student_id)
    if stud:
        await create_notification(db, corr.institution_id, stud.user_id, f"correction_{payload.decision}", f"Correction {payload.decision.title()}", f"Your attendance correction request was {payload.decision}.")
    await db.commit()
    return {"id": str(corr.id), "status": corr.status}
