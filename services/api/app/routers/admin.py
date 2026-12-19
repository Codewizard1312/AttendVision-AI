from __future__ import annotations

import csv
import io
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import hash_password
from app.models.academic import CourseOffering, FacultyAssignment, StudentEnrollment, Subject
from app.models.attendance import AttendanceCorrection, AttendancePolicy
from app.models.identity import Faculty, Role, Student, User, UserRole
from app.models.institution import Campus, Classroom, Department, Section, Semester, AcademicProgram
from app.models.platform import AuditLog, DataDeletionRequest, SecurityEvent
from app.services.audit import log_audit
from app.services.deps import CurrentUserContext, assert_same_tenant, require_roles

router = APIRouter(prefix="/admin", tags=["admin"])
ADMIN_ROLES = ("college_admin", "super_admin")


class DepartmentCreate(BaseModel):
    name: str
    code: str


class SubjectCreate(BaseModel):
    department_id: uuid.UUID
    code: str
    name: str
    credits: int = 3
    subject_type: str = "theory"


class ClassroomCreate(BaseModel):
    campus_id: uuid.UUID
    code: str
    name: str
    building: str | None = None
    floor: str | None = None
    capacity: int = 60


class PolicyUpdate(BaseModel):
    name: str = "Default Institution Policy"
    minimum_percentage: float = 75.0
    late_counts_as_present: bool = True
    late_weight: float = 1.0
    max_risk_score_auto_approve: float = 0.35


class StudentCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    roll_number: str
    enrollment_number: str
    department_id: uuid.UUID
    program_id: uuid.UUID
    semester_id: uuid.UUID
    section_id: uuid.UUID
    admission_year: int = 2025


class OfferingCreate(BaseModel):
    subject_id: uuid.UUID
    section_id: uuid.UUID
    semester_id: uuid.UUID
    classroom_id: uuid.UUID | None = None


@router.get("/departments")
async def list_departments(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "faculty", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(Department) if ctx.is_super_admin else select(Department).where(Department.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(Department.code))).scalars().all()
    return {"items": [{"id": str(d.id), "code": d.code, "name": d.name, "is_active": d.is_active} for d in rows]}


@router.post("/departments")
async def create_department(payload: DepartmentCreate, ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    if ctx.institution_id is None:
        raise HTTPException(status_code=400, detail="Institution context required")
    dept = Department(institution_id=ctx.institution_id, name=payload.name, code=payload.code.upper())
    db.add(dept)
    await log_audit(db, "DEPARTMENT_CREATED", "department", actor_user_id=ctx.user.id, institution_id=ctx.institution_id, details={"code": dept.code})
    await db.commit()
    await db.refresh(dept)
    return {"id": str(dept.id), "code": dept.code, "name": dept.name}


@router.get("/subjects")
async def list_subjects(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "faculty", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(Subject) if ctx.is_super_admin else select(Subject).where(Subject.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(Subject.code))).scalars().all()
    return {"items": [{"id": str(s.id), "code": s.code, "name": s.name, "credits": s.credits, "subject_type": s.subject_type} for s in rows]}


@router.post("/subjects")
async def create_subject(payload: SubjectCreate, ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    dept = await db.get(Department, payload.department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found")
    assert_same_tenant(ctx, dept.institution_id)
    sub = Subject(institution_id=dept.institution_id, department_id=dept.id, code=payload.code.upper(), name=payload.name, credits=payload.credits, subject_type=payload.subject_type)
    db.add(sub)
    await db.commit()
    await db.refresh(sub)
    return {"id": str(sub.id), "code": sub.code, "name": sub.name}


@router.get("/classrooms")
async def list_classrooms(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "faculty", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(Classroom) if ctx.is_super_admin else select(Classroom).where(Classroom.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(Classroom.code))).scalars().all()
    return {"items": [{"id": str(c.id), "code": c.code, "name": c.name, "building": c.building, "floor": c.floor, "capacity": c.capacity} for c in rows]}


@router.post("/classrooms")
async def create_classroom(payload: ClassroomCreate, ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    campus = await db.get(Campus, payload.campus_id)
    if campus is None:
        raise HTTPException(status_code=404, detail="Campus not found")
    assert_same_tenant(ctx, campus.institution_id)
    room = Classroom(institution_id=campus.institution_id, **payload.model_dump())
    db.add(room)
    await db.commit()
    await db.refresh(room)
    return {"id": str(room.id), "code": room.code, "name": room.name}


@router.get("/course-offerings")
async def list_offerings(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "faculty", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(CourseOffering, Subject, Section).join(Subject, CourseOffering.subject_id == Subject.id).join(Section, CourseOffering.section_id == Section.id)
    if not ctx.is_super_admin:
        stmt = stmt.where(CourseOffering.institution_id == ctx.institution_id)
    if ctx.has_role("faculty") and not ctx.has_role("college_admin", "hod", "super_admin"):
        fac = (await db.execute(select(Faculty).where(Faculty.user_id == ctx.user.id))).scalar_one_or_none()
        if fac is None:
            return {"items": []}
        stmt = stmt.join(FacultyAssignment, (FacultyAssignment.course_offering_id == CourseOffering.id) & (FacultyAssignment.faculty_id == fac.id))
    rows = (await db.execute(stmt)).all()
    return {"items": [{"id": str(o.id), "subject_code": sub.code, "subject_name": sub.name, "section_name": sec.name, "classroom_id": str(o.classroom_id) if o.classroom_id else None} for o, sub, sec in rows]}


@router.post("/course-offerings")
async def create_offering(payload: OfferingCreate, ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    sub = await db.get(Subject, payload.subject_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Subject not found")
    assert_same_tenant(ctx, sub.institution_id)
    off = CourseOffering(institution_id=sub.institution_id, **payload.model_dump())
    db.add(off)
    await db.commit()
    await db.refresh(off)
    return {"id": str(off.id)}


@router.get("/students")
async def list_students(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "faculty", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(Student, User, Department).join(User, Student.user_id == User.id).join(Department, Student.department_id == Department.id)
    if not ctx.is_super_admin:
        stmt = stmt.where(Student.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(Student.roll_number))).all()
    return {"items": [{"id": str(s.id), "full_name": u.full_name, "email": u.email, "roll_number": s.roll_number, "enrollment_number": s.enrollment_number, "department": d.code, "admission_year": s.admission_year, "non_biometric_approved": s.non_biometric_approved, "status": s.status} for s, u, d in rows]}


@router.post("/students")
async def create_student(payload: StudentCreate, ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    dept = await db.get(Department, payload.department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found")
    assert_same_tenant(ctx, dept.institution_id)
    role = (await db.execute(select(Role).where(Role.code == "student"))).scalar_one_or_none()
    if role is None:
        role = Role(code="student", name="Student")
        db.add(role)
        await db.flush()
    user = User(institution_id=dept.institution_id, email=payload.email.lower(), password_hash=hash_password(payload.password), full_name=payload.full_name)
    db.add(user)
    await db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id, institution_id=dept.institution_id))
    stud = Student(
        institution_id=dept.institution_id, user_id=user.id, roll_number=payload.roll_number,
        enrollment_number=payload.enrollment_number, department_id=payload.department_id,
        program_id=payload.program_id, semester_id=payload.semester_id, section_id=payload.section_id,
        admission_year=payload.admission_year,
    )
    db.add(stud)
    await db.commit()
    await db.refresh(stud)
    return {"id": str(stud.id), "roll_number": stud.roll_number, "email": user.email}


@router.post("/students/import")
async def import_students_csv(file: UploadFile = File(...), ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    content = (await file.read()).decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(content))
    required_cols = {"email", "full_name", "roll_number", "enrollment_number"}
    if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
        raise HTTPException(status_code=422, detail=f"CSV must contain columns: {sorted(required_cols)}")
    imported = 0
    errors: list[dict] = []
    for idx, row in enumerate(reader, start=2):
        email = (row.get("email") or "").strip().lower()
        roll = (row.get("roll_number") or "").strip()
        if not email or not roll:
            errors.append({"row": idx, "error": "Missing email or roll_number"})
            continue
        imported += 1
    await log_audit(db, "STUDENTS_CSV_VALIDATED", "student", actor_user_id=ctx.user.id, institution_id=ctx.institution_id, details={"valid_rows": imported, "error_count": len(errors)})
    await db.commit()
    return {"validated_rows": imported, "errors": errors, "note": "Bind department/program/semester/section IDs via /admin/students to commit invitations."}


@router.get("/faculty")
async def list_faculty(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(Faculty, User, Department).join(User, Faculty.user_id == User.id).join(Department, Faculty.department_id == Department.id)
    if not ctx.is_super_admin:
        stmt = stmt.where(Faculty.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt)).all()
    return {"items": [{"id": str(f.id), "full_name": u.full_name, "email": u.email, "employee_code": f.employee_code, "department": d.code, "designation": f.designation} for f, u, d in rows]}


@router.get("/corrections")
async def list_corrections(ctx: CurrentUserContext = Depends(require_roles("faculty", "hod", "college_admin", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(AttendanceCorrection, Student, User).join(Student, AttendanceCorrection.student_id == Student.id).join(User, Student.user_id == User.id)
    if not ctx.is_super_admin:
        stmt = stmt.where(AttendanceCorrection.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(AttendanceCorrection.created_at.desc()))).all()
    return {"items": [{"id": str(c.id), "student_name": u.full_name, "roll_number": s.roll_number, "requested_status": c.requested_status, "reason": c.reason, "status": c.status, "created_at": c.created_at.isoformat()} for c, s, u in rows]}


@router.get("/policies")
async def get_policies(ctx: CurrentUserContext = Depends(require_roles("college_admin", "hod", "super_admin")), db: AsyncSession = Depends(get_db)):
    stmt = select(AttendancePolicy) if ctx.is_super_admin else select(AttendancePolicy).where(AttendancePolicy.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt)).scalars().all()
    return {"items": [{"id": str(p.id), "name": p.name, "minimum_percentage": p.minimum_percentage, "late_counts_as_present": p.late_counts_as_present, "max_risk_score_auto_approve": p.max_risk_score_auto_approve, "is_default": p.is_default} for p in rows]}


@router.post("/policies")
async def upsert_policy(payload: PolicyUpdate, ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    if ctx.institution_id is None:
        raise HTTPException(status_code=400, detail="Institution context required")
    pol = (await db.execute(select(AttendancePolicy).where(AttendancePolicy.institution_id == ctx.institution_id, AttendancePolicy.is_default.is_(True)))).scalar_one_or_none()
    if pol is None:
        pol = AttendancePolicy(institution_id=ctx.institution_id, is_default=True, **payload.model_dump())
        db.add(pol)
    else:
        for k, v in payload.model_dump().items():
            setattr(pol, k, v)
    await db.commit()
    return {"id": str(pol.id), **payload.model_dump()}


@router.get("/security-events")
async def list_security_events(ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES, "hod")), db: AsyncSession = Depends(get_db)):
    stmt = select(SecurityEvent) if ctx.is_super_admin else select(SecurityEvent).where(SecurityEvent.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(SecurityEvent.created_at.desc()).limit(100))).scalars().all()
    return {"items": [{"id": str(e.id), "event_type": e.event_type, "severity": e.severity, "description": e.description, "resolved": e.resolved, "created_at": e.created_at.isoformat()} for e in rows]}


@router.get("/audit-logs")
async def list_audit_logs(ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    stmt = select(AuditLog) if ctx.is_super_admin else select(AuditLog).where(AuditLog.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(AuditLog.created_at.desc()).limit(100))).scalars().all()
    return {"items": [{"id": str(a.id), "action": a.action, "entity_type": a.entity_type, "entity_id": a.entity_id, "details": a.details, "created_at": a.created_at.isoformat()} for a in rows]}


@router.get("/deletion-requests")
async def list_deletion_requests(ctx: CurrentUserContext = Depends(require_roles(*ADMIN_ROLES)), db: AsyncSession = Depends(get_db)):
    stmt = select(DataDeletionRequest) if ctx.is_super_admin else select(DataDeletionRequest).where(DataDeletionRequest.institution_id == ctx.institution_id)
    rows = (await db.execute(stmt.order_by(DataDeletionRequest.created_at.desc()))).scalars().all()
    return {"items": [{"id": str(r.id), "user_id": str(r.user_id), "scope": r.scope, "status": r.status, "reason": r.reason, "created_at": r.created_at.isoformat()} for r in rows]}
