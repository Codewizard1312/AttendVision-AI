from __future__ import annotations

import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.academic import CourseOffering, StudentEnrollment, Subject, Timetable, TimetableEntry
from app.models.attendance import AttendanceCorrection, AttendancePolicy, AttendanceRecord, AttendanceSession, LeaveRequest
from app.models.identity import Student
from app.models.institution import Classroom, Department, Section, Semester
from app.services.analytics import calculate_attendance_stats
from app.services.deps import CurrentUserContext, require_roles

router = APIRouter(prefix="/students", tags=["students"])


class CorrectionCreate(BaseModel):
    attendance_session_id: uuid.UUID
    requested_status: str = Field(pattern="^(present|late|excused)$")
    reason: str = Field(min_length=5, max_length=1000)


class LeaveRequestCreate(BaseModel):
    start_date: date
    end_date: date
    leave_type: str = Field(default="medical", pattern="^(medical|academic|personal|emergency)$")
    reason: str = Field(min_length=5, max_length=1000)


async def _get_student(ctx: CurrentUserContext, db: AsyncSession) -> Student:
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


@router.get("/me")
async def get_my_profile(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    s = await _get_student(ctx, db)
    dept = await db.get(Department, s.department_id)
    sem = await db.get(Semester, s.semester_id)
    sec = await db.get(Section, s.section_id)
    return {
        "id": str(s.id),
        "full_name": ctx.user.full_name,
        "email": ctx.user.email,
        "roll_number": s.roll_number,
        "enrollment_number": s.enrollment_number,
        "department": dept.name if dept else None,
        "semester": sem.name if sem else None,
        "section": sec.name if sec else None,
        "admission_year": s.admission_year,
        "non_biometric_approved": s.non_biometric_approved,
        "status": s.status,
    }


@router.get("/me/timetable")
async def get_my_timetable(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    s = await _get_student(ctx, db)
    rows = (
        await db.execute(
            select(TimetableEntry, CourseOffering, Subject, Classroom)
            .join(Timetable, TimetableEntry.timetable_id == Timetable.id)
            .join(CourseOffering, TimetableEntry.course_offering_id == CourseOffering.id)
            .join(Subject, CourseOffering.subject_id == Subject.id)
            .outerjoin(Classroom, TimetableEntry.classroom_id == Classroom.id)
            .where(Timetable.section_id == s.section_id, Timetable.is_active.is_(True))
            .order_by(TimetableEntry.day_of_week, TimetableEntry.start_time)
        )
    ).all()
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return {
        "items": [
            {
                "id": str(entry.id),
                "day_of_week": entry.day_of_week,
                "day_name": day_names[entry.day_of_week % 7],
                "start_time": entry.start_time.strftime("%H:%M"),
                "end_time": entry.end_time.strftime("%H:%M"),
                "subject_code": subject.code,
                "subject_name": subject.name,
                "classroom": classroom.code if classroom else None,
                "course_offering_id": str(offering.id),
            }
            for entry, offering, subject, classroom in rows
        ]
    }


@router.get("/me/attendance")
async def get_my_attendance(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    s = await _get_student(ctx, db)
    rows = (
        await db.execute(
            select(AttendanceRecord, AttendanceSession, CourseOffering, Subject)
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(CourseOffering, AttendanceSession.course_offering_id == CourseOffering.id)
            .join(Subject, CourseOffering.subject_id == Subject.id)
            .where(AttendanceRecord.student_id == s.id)
            .order_by(AttendanceSession.lecture_date.desc(), AttendanceRecord.marked_at.desc())
        )
    ).all()
    return {
        "items": [
            {
                "id": str(rec.id),
                "session_id": str(sess.id),
                "lecture_date": sess.lecture_date.isoformat(),
                "subject_code": sub.code,
                "subject_name": sub.name,
                "status": rec.status,
                "verification_method": rec.verification_method,
                "marked_at": rec.marked_at.isoformat(),
                "remarks": rec.remarks,
            }
            for rec, sess, _off, sub in rows
        ]
    }


@router.get("/me/analytics")
async def get_my_analytics(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    s = await _get_student(ctx, db)
    policy = (
        await db.execute(
            select(AttendancePolicy).where(
                AttendancePolicy.institution_id == s.institution_id,
                AttendancePolicy.is_default.is_(True),
            ).limit(1)
        )
    ).scalar_one_or_none()
    min_pct = policy.minimum_percentage if policy else 75.0
    late_counts = policy.late_counts_as_present if policy else True
    late_weight = policy.late_weight if policy else 1.0
    excused_excl = policy.excused_excluded_from_denominator if policy else True

    rows = (
        await db.execute(
            select(AttendanceRecord, AttendanceSession, Subject)
            .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
            .join(CourseOffering, AttendanceSession.course_offering_id == CourseOffering.id)
            .join(Subject, CourseOffering.subject_id == Subject.id)
            .where(AttendanceRecord.student_id == s.id)
        )
    ).all()

    all_statuses = [rec.status for rec, _sess, _sub in rows]
    overall = calculate_attendance_stats(all_statuses, min_pct, late_counts, late_weight, excused_excl)

    by_subject: dict[str, dict] = {}
    for rec, _sess, sub in rows:
        bucket = by_subject.setdefault(sub.code, {"code": sub.code, "name": sub.name, "statuses": []})
        bucket["statuses"].append(rec.status)

    subjects_out = []
    for data in by_subject.values():
        st = calculate_attendance_stats(data["statuses"], min_pct, late_counts, late_weight, excused_excl)
        subjects_out.append({"subject_code": data["code"], "subject_name": data["name"], **st.__dict__})

    return {"overall": overall.__dict__, "subjects": subjects_out}


@router.post("/me/corrections")
async def submit_correction(
    payload: CorrectionCreate,
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    s = await _get_student(ctx, db)
    sess = await db.get(AttendanceSession, payload.attendance_session_id)
    if sess is None or sess.institution_id != s.institution_id:
        raise HTTPException(status_code=404, detail="Attendance session not found")

    existing_rec = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.student_id == s.id,
                AttendanceRecord.attendance_session_id == sess.id,
            )
        )
    ).scalar_one_or_none()
    corr = AttendanceCorrection(
        institution_id=s.institution_id,
        attendance_record_id=existing_rec.id if existing_rec else None,
        attendance_session_id=sess.id,
        student_id=s.id,
        requested_status=payload.requested_status,
        reason=payload.reason,
        status="pending",
    )
    db.add(corr)
    await db.commit()
    await db.refresh(corr)
    return {"id": str(corr.id), "status": corr.status}


@router.post("/me/leave-requests")
async def submit_leave_request(
    payload: LeaveRequestCreate,
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=422, detail="end_date cannot precede start_date")
    s = await _get_student(ctx, db)
    lr = LeaveRequest(institution_id=s.institution_id, student_id=s.id, **payload.model_dump())
    db.add(lr)
    await db.commit()
    await db.refresh(lr)
    return {"id": str(lr.id), "status": lr.status}


@router.get("/me/leave-requests")
async def list_leave_requests(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    s = await _get_student(ctx, db)
    rows = (
        await db.execute(
            select(LeaveRequest).where(LeaveRequest.student_id == s.id).order_by(LeaveRequest.created_at.desc())
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": str(r.id),
                "start_date": r.start_date.isoformat(),
                "end_date": r.end_date.isoformat(),
                "leave_type": r.leave_type,
                "reason": r.reason,
                "status": r.status,
            }
            for r in rows
        ]
    }
