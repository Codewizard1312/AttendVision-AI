"""
Synthetic demonstration database seeder for LOCAL DEVELOPMENT ONLY.
NEVER run in production. Requires ALLOW_DEMO_SEED=true and APP_ENV != production.
"""
from __future__ import annotations

import asyncio
import os
import secrets
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

API_DIR = str(Path(__file__).resolve().parents[2] / "services" / "api")
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from sqlalchemy import select
from app.core.database import get_session_maker, init_db
from app.core.security import hash_password
from app.models import (
    AcademicProgram, AcademicYear, AttendancePolicy, AttendanceRecord,
    AttendanceSession, Campus, CampusGeofence, Classroom, CourseOffering,
    Department, Faculty, FacultyAssignment, Institution, ModelVersion,
    Notification, Role, Section, Semester, Student, StudentEnrollment,
    Subject, Timetable, TimetableEntry, User, UserRole,
)


async def seed() -> None:
    app_env = os.getenv("APP_ENV", "development").lower()
    allow_seed = os.getenv("ALLOW_DEMO_SEED", "true").lower() == "true"
    if app_env == "production" or not allow_seed:
        raise RuntimeError("Refusing to seed demo accounts: set APP_ENV!=production and ALLOW_DEMO_SEED=true")

    demo_password = os.getenv("DEMO_USER_PASSWORD") or f"Dev-{secrets.token_urlsafe(9)}"
    await init_db()
    sm = get_session_maker()

    async with sm() as db:
        existing = (await db.execute(select(Institution).where(Institution.code == "NIT-DEMO"))).scalar_one_or_none()
        if existing is not None:
            print("Demo data already seeded for NIT-DEMO.")
            return

        # 1. Roles
        role_map: dict[str, Role] = {}
        for code, name in [
            ("super_admin", "Super Administrator"),
            ("college_admin", "College Administrator"),
            ("hod", "Head of Department"),
            ("faculty", "Faculty"),
            ("student", "Student"),
        ]:
            r = (await db.execute(select(Role).where(Role.code == code))).scalar_one_or_none()
            if r is None:
                r = Role(code=code, name=name)
                db.add(r)
                await db.flush()
            role_map[code] = r

        # 2. Institution A (primary demo tenant) + Campus + Geofence
        inst = Institution(name="Demo Institute of Technology (Synthetic)", code="NIT-DEMO", timezone="Asia/Kolkata", contact_email="admin@demo-college.local")
        db.add(inst)
        await db.flush()

        campus = Campus(institution_id=inst.id, name="Main Academic Campus", code="MAIN", address="Sector 12, Demo City", latitude=28.6139, longitude=77.2090)
        db.add(campus)
        await db.flush()

        db.add(CampusGeofence(
            institution_id=inst.id, campus_id=campus.id, name="Main Campus Circle",
            geofence_type="circle", center_latitude=28.6139, center_longitude=77.2090,
            radius_meters=350.0, max_accuracy_meters=120.0, is_active=True,
        ))

        room_301 = Classroom(institution_id=inst.id, campus_id=campus.id, code="AI-301", name="AIML Lecture Hall 301", building="Block A", floor="3", capacity=60, latitude=28.6140, longitude=77.2091)
        room_lab = Classroom(institution_id=inst.id, campus_id=campus.id, code="AI-LAB2", name="Computer Vision Lab 2", building="Block A", floor="2", capacity=40, latitude=28.6138, longitude=77.2089)
        db.add_all([room_301, room_lab])

        dept = Department(institution_id=inst.id, name="Computer Science & AI/ML", code="CSE-AIML")
        db.add(dept)
        await db.flush()

        prog = AcademicProgram(institution_id=inst.id, department_id=dept.id, name="B.Tech CSE (AI & ML)", code="BT-AIML", duration_years=4)
        yr = AcademicYear(institution_id=inst.id, name="2026-2027", start_date=date(2026, 7, 1), end_date=date(2027, 5, 31), is_current=True)
        db.add_all([prog, yr])
        await db.flush()

        sem = Semester(institution_id=inst.id, academic_year_id=yr.id, program_id=prog.id, number=5, name="Semester 5", start_date=date(2026, 7, 15), end_date=date(2026, 12, 20), is_current=True)
        db.add(sem)
        await db.flush()

        sec_a = Section(institution_id=inst.id, semester_id=sem.id, name="A", capacity=60)
        db.add(sec_a)
        await db.flush()

        policy = AttendancePolicy(institution_id=inst.id, name="Standard 75% Policy", minimum_percentage=75.0, is_default=True)
        mv = ModelVersion(name="opencv_yunet_sface", version="sface-v1-mit", task_type="detection+embedding", embedding_dim=128, license_name="MIT (opencv_zoo)", commercial_use_allowed=True, calibrated_threshold=0.55, is_active=True)
        db.add_all([policy, mv])

        # 3. Demo Users (passwords hashed with Argon2)
        pw_hash = hash_password(demo_password)
        def mk_user(email, full_name, role_code):
            u = User(institution_id=inst.id, email=email, password_hash=pw_hash, full_name=full_name)
            db.add(u)
            return u, role_code

        u_admin, r_a = mk_user("admin@demo.attendvision.local", "Dr. Kavita Mehta (Demo Admin)", "college_admin")
        u_hod, r_h = mk_user("hod@demo.attendvision.local", "Prof. Rajesh Verma (Demo HOD)", "hod")
        u_fac, r_f = mk_user("faculty@demo.attendvision.local", "Dr. Ananya Sharma (Demo Faculty)", "faculty")
        u_stud, r_s = mk_user("student@demo.attendvision.local", "Aarav Patel (Demo Student)", "student")
        u_stud2, r_s2 = mk_user("student2@demo.attendvision.local", "Diya Nair (Demo Student)", "student")
        await db.flush()
        for u, rc in [(u_admin, r_a), (u_hod, r_h), (u_fac, r_f), (u_stud, r_s), (u_stud2, r_s2)]:
            db.add(UserRole(user_id=u.id, role_id=role_map[rc].id, institution_id=inst.id))
        dept.hod_user_id = u_hod.id

        fac = Faculty(institution_id=inst.id, user_id=u_fac.id, employee_code="FAC-101", department_id=dept.id, designation="Associate Professor")
        stud = Student(institution_id=inst.id, user_id=u_stud.id, roll_number="AIML24001", enrollment_number="EN2024AIML001", department_id=dept.id, program_id=prog.id, semester_id=sem.id, section_id=sec_a.id, admission_year=2024)
        stud2 = Student(institution_id=inst.id, user_id=u_stud2.id, roll_number="AIML24002", enrollment_number="EN2024AIML002", department_id=dept.id, program_id=prog.id, semester_id=sem.id, section_id=sec_a.id, admission_year=2024, non_biometric_approved=True)
        db.add_all([fac, stud, stud2])
        await db.flush()

        # 4. Subjects, Offerings, Enrollments, Timetable
        sub_ml = Subject(institution_id=inst.id, department_id=dept.id, code="AI301", name="Machine Learning", credits=4, subject_type="theory")
        sub_cv = Subject(institution_id=inst.id, department_id=dept.id, code="AI302", name="Computer Vision", credits=4, subject_type="theory")
        sub_db = Subject(institution_id=inst.id, department_id=dept.id, code="CS304", name="Database Systems", credits=3, subject_type="theory")
        db.add_all([sub_ml, sub_cv, sub_db])
        await db.flush()

        off_ml = CourseOffering(institution_id=inst.id, subject_id=sub_ml.id, section_id=sec_a.id, semester_id=sem.id, classroom_id=room_301.id)
        off_cv = CourseOffering(institution_id=inst.id, subject_id=sub_cv.id, section_id=sec_a.id, semester_id=sem.id, classroom_id=room_lab.id)
        off_db = CourseOffering(institution_id=inst.id, subject_id=sub_db.id, section_id=sec_a.id, semester_id=sem.id, classroom_id=room_301.id)
        db.add_all([off_ml, off_cv, off_db])
        await db.flush()

        for off in (off_ml, off_cv, off_db):
            db.add(FacultyAssignment(institution_id=inst.id, faculty_id=fac.id, course_offering_id=off.id))
            db.add(StudentEnrollment(institution_id=inst.id, student_id=stud.id, course_offering_id=off.id))
            db.add(StudentEnrollment(institution_id=inst.id, student_id=stud2.id, course_offering_id=off.id))

        tt = Timetable(institution_id=inst.id, section_id=sec_a.id, semester_id=sem.id, name="Sem 5 Section A", is_active=True)
        db.add(tt)
        await db.flush()
        for dow in range(5):
            db.add(TimetableEntry(institution_id=inst.id, timetable_id=tt.id, course_offering_id=off_ml.id, classroom_id=room_301.id, day_of_week=dow, start_time=time(9, 30), end_time=time(10, 30)))
            db.add(TimetableEntry(institution_id=inst.id, timetable_id=tt.id, course_offering_id=off_cv.id, classroom_id=room_lab.id, day_of_week=dow, start_time=time(11, 0), end_time=time(12, 0)))
            db.add(TimetableEntry(institution_id=inst.id, timetable_id=tt.id, course_offering_id=off_db.id, classroom_id=room_301.id, day_of_week=dow, start_time=time(14, 0), end_time=time(15, 0)))

        # 5. Historical closed sessions + one active session (synthetic demo data)
        now = datetime.now(timezone.utc)
        for day_offset, off, statuses in [
            (7, off_ml, ("present", "present")),
            (5, off_ml, ("present", "absent")),
            (3, off_ml, ("late", "present")),
            (6, off_cv, ("present", "present")),
            (4, off_cv, ("absent", "present")),
            (2, off_cv, ("present", "late")),
            (5, off_db, ("absent", "present")),
            (1, off_db, ("absent", "present")),
        ]:
            t = now - timedelta(days=day_offset)
            s = AttendanceSession(
                institution_id=inst.id, course_offering_id=off.id, faculty_id=fac.id,
                classroom_id=off.classroom_id, policy_id=policy.id, lecture_date=t.date(),
                lecture_start_time=t, opening_time=t, closing_time=t + timedelta(minutes=20),
                status="closed",
            )
            db.add(s)
            await db.flush()
            db.add(AttendanceRecord(institution_id=inst.id, attendance_session_id=s.id, student_id=stud.id, status=statuses[0], verification_method="seed_demo_synthetic", marked_at=t))
            db.add(AttendanceRecord(institution_id=inst.id, attendance_session_id=s.id, student_id=stud2.id, status=statuses[1], verification_method="seed_demo_synthetic", marked_at=t))

        active_sess = AttendanceSession(
            institution_id=inst.id, course_offering_id=off_ml.id, faculty_id=fac.id,
            classroom_id=room_301.id, policy_id=policy.id, lecture_date=now.date(),
            lecture_start_time=now, opening_time=now, closing_time=now + timedelta(hours=2),
            status="active", required_methods=["face", "liveness", "gps", "qr"],
        )
        db.add(active_sess)
        db.add(Notification(institution_id=inst.id, user_id=u_stud.id, category="shortage_alert", title="Attendance Warning: CS304", body="Your synthetic demo attendance in Database Systems is below 75%."))
        await db.commit()

        print("Synthetic demo seed complete!")
        print("Accounts (password set via DEMO_USER_PASSWORD or ephemeral value):")
        print("  admin@demo.attendvision.local")
        print("  hod@demo.attendvision.local")
        print("  faculty@demo.attendvision.local")
        print("  student@demo.attendvision.local")
        print("  student2@demo.attendvision.local (non-biometric alternative approved)")
        if not os.getenv("DEMO_USER_PASSWORD"):
            print(f"  Generated local dev password: {demo_password}")


if __name__ == "__main__":
    asyncio.run(seed())
