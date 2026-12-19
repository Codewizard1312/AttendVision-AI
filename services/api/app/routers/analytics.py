from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.academic import CourseOffering, Subject
from app.models.attendance import AttendanceRecord, AttendanceSession
from app.models.identity import Faculty, Student, User
from app.models.institution import Department
from app.models.platform import ReportExport, SecurityEvent
from app.services.analytics import (
    calculate_attendance_stats, export_rows_to_csv, export_rows_to_pdf, export_rows_to_xlsx,
)
from app.services.deps import CurrentUserContext, require_roles

router = APIRouter(tags=["analytics"])


class ExportRequest(BaseModel):
    report_type: str = Field(default="attendance_summary", pattern="^(attendance_summary|shortage_list)$")
    export_format: str = Field(default="csv", pattern="^(csv|xlsx|pdf)$")
    department_id: uuid.UUID | None = None


@router.get("/analytics/student")
async def student_analytics(ctx: CurrentUserContext = Depends(require_roles("student")), db: AsyncSession = Depends(get_db)):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    statuses = list((await db.execute(select(AttendanceRecord.status).where(AttendanceRecord.student_id == student.id))).scalars().all())
    return calculate_attendance_stats(statuses).__dict__


@router.get("/analytics/faculty")
async def faculty_analytics(ctx: CurrentUserContext = Depends(require_roles("faculty", "hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    fac = (await db.execute(select(Faculty).where(Faculty.user_id == ctx.user.id))).scalar_one_or_none()
    stmt = select(AttendanceSession)
    if fac and not ctx.has_role("college_admin", "super_admin"):
        stmt = stmt.where(AttendanceSession.faculty_id == fac.id)
    elif not ctx.is_super_admin:
        stmt = stmt.where(AttendanceSession.institution_id == ctx.institution_id)
    sessions = (await db.execute(stmt)).scalars().all()
    ids = [s.id for s in sessions]
    statuses = list((await db.execute(select(AttendanceRecord.status).where(AttendanceRecord.attendance_session_id.in_(ids)))).scalars().all()) if ids else []
    return {
        "total_sessions": len(sessions),
        "active_sessions": sum(1 for s in sessions if s.status == "active"),
        "closed_sessions": sum(1 for s in sessions if s.status == "closed"),
        "attendance": calculate_attendance_stats(statuses).__dict__,
    }


@router.get("/analytics/department")
async def department_analytics(department_id: uuid.UUID | None = None, ctx: CurrentUserContext = Depends(require_roles("hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(Department)
    if not ctx.is_super_admin:
        stmt = stmt.where(Department.institution_id == ctx.institution_id)
    if department_id:
        stmt = stmt.where(Department.id == department_id)
    depts = (await db.execute(stmt)).scalars().all()
    out = []
    for d in depts:
        stud_count = (await db.execute(select(func.count(Student.id)).where(Student.department_id == d.id))).scalar_one()
        fac_count = (await db.execute(select(func.count(Faculty.id)).where(Faculty.department_id == d.id))).scalar_one()
        statuses = list((await db.execute(select(AttendanceRecord.status).join(Student, AttendanceRecord.student_id == Student.id).where(Student.department_id == d.id))).scalars().all())
        stats = calculate_attendance_stats(statuses)
        out.append({"department_id": str(d.id), "code": d.code, "name": d.name, "student_count": stud_count, "faculty_count": fac_count, "attendance_percentage": stats.percentage, "conducted_records": stats.conducted})
    return {"departments": out}


@router.get("/analytics/institution")
async def institution_analytics(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "super_admin")), db: AsyncSession = Depends(get_db)):
    tf = [] if ctx.is_super_admin else [Student.institution_id == ctx.institution_id]
    total_students = (await db.execute(select(func.count(Student.id)).where(*tf))).scalar_one()
    total_faculty = (await db.execute(select(func.count(Faculty.id)).where(*([] if ctx.is_super_admin else [Faculty.institution_id == ctx.institution_id])))).scalar_one()
    total_departments = (await db.execute(select(func.count(Department.id)).where(*([] if ctx.is_super_admin else [Department.institution_id == ctx.institution_id])))).scalar_one()
    active_sessions = (await db.execute(select(func.count(AttendanceSession.id)).where(AttendanceSession.status == "active", *([] if ctx.is_super_admin else [AttendanceSession.institution_id == ctx.institution_id])))).scalar_one()
    sec_events = (await db.execute(select(func.count(SecurityEvent.id)).where(SecurityEvent.resolved.is_(False), *([] if ctx.is_super_admin else [SecurityEvent.institution_id == ctx.institution_id])))).scalar_one()
    all_statuses = list((await db.execute(select(AttendanceRecord.status).where(*([] if ctx.is_super_admin else [AttendanceRecord.institution_id == ctx.institution_id])))).scalars().all())
    return {
        "total_students": total_students, "total_faculty": total_faculty,
        "total_departments": total_departments, "active_sessions": active_sessions,
        "open_security_events": sec_events,
        "overall_attendance": calculate_attendance_stats(all_statuses).__dict__,
    }


@router.post("/reports/export")
async def export_report(payload: ExportRequest, ctx: CurrentUserContext = Depends(require_roles("faculty", "hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = (
        select(AttendanceRecord, AttendanceSession, Student, User, Subject)
        .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
        .join(Student, AttendanceRecord.student_id == Student.id)
        .join(User, Student.user_id == User.id)
        .join(CourseOffering, AttendanceSession.course_offering_id == CourseOffering.id)
        .join(Subject, CourseOffering.subject_id == Subject.id)
    )
    if not ctx.is_super_admin:
        stmt = stmt.where(AttendanceRecord.institution_id == ctx.institution_id)
    if payload.department_id:
        stmt = stmt.where(Student.department_id == payload.department_id)
    rows_raw = (await db.execute(stmt.order_by(AttendanceSession.lecture_date.desc(), Student.roll_number))).all()
    if payload.report_type == "shortage_list":
        headers = ["Roll Number", "Student Name", "Attended", "Conducted", "Percentage", "Classes Needed (75%)"]
        grouped: dict[uuid.UUID, dict] = {}
        for rec, _sess, stud, usr, _sub in rows_raw:
            grouped.setdefault(stud.id, {"roll": stud.roll_number, "name": usr.full_name, "statuses": []})["statuses"].append(rec.status)
        rows = []
        for b in grouped.values():
            st = calculate_attendance_stats(b["statuses"])
            if st.is_shortage:
                rows.append([b["roll"], b["name"], st.attended, st.conducted, f"{st.percentage}%", st.classes_needed_for_target])
        title = "AttendVision AI - Shortage Report"
    else:
        headers = ["Date", "Subject", "Roll Number", "Student Name", "Status", "Method", "Risk Score"]
        rows = [[sess.lecture_date.isoformat(), f"{sub.code} - {sub.name}", stud.roll_number, usr.full_name, rec.status, rec.verification_method, rec.risk_score] for rec, sess, stud, usr, sub in rows_raw]
        title = "AttendVision AI - Attendance Summary"
    if ctx.institution_id:
        db.add(ReportExport(institution_id=ctx.institution_id, requested_by_id=ctx.user.id, report_type=payload.report_type, export_format=payload.export_format, filters_json=payload.model_dump(mode="json"), row_count=len(rows)))
        await db.commit()
    if payload.export_format == "csv":
        return Response(content=export_rows_to_csv(headers, rows), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{payload.report_type}.csv"'})
    if payload.export_format == "xlsx":
        return Response(content=export_rows_to_xlsx(title, headers, rows), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="{payload.report_type}.xlsx"'})
    return Response(content=export_rows_to_pdf(title, headers, rows), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{payload.report_type}.pdf"'})
