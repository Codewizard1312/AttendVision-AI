from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

API_DIR = str(Path(__file__).resolve().parents[1])
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

os.environ["RATE_LIMIT_ENABLED"] = "false"

from app.core.database import get_session_maker, reset_engine_for_tests
from app.core.security import hash_password, sign_qr_token
from app.main import app
from app.models import (
    AcademicProgram, AcademicYear, AttendancePolicy, AttendanceRecord,
    Campus, CampusGeofence, Classroom, CourseOffering, Department,
    Faculty, FacultyAssignment, Institution, Role, Section, Semester,
    Student, StudentEnrollment, Subject, User, UserRole, VerificationChallenge,
)


@pytest_asyncio.fixture
async def sec_env():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    await reset_engine_for_tests(f"sqlite+aiosqlite:///{tmp.name}")
    sm = get_session_maker()
    async with sm() as db:
        roles = {}
        for c in ("college_admin", "faculty", "student"):
            r = Role(code=c, name=c)
            db.add(r)
            await db.flush()
            roles[c] = r
        inst = Institution(name="Sec Inst", code="SEC-1")
        db.add(inst)
        await db.flush()
        campus = Campus(institution_id=inst.id, name="Main", code="M", latitude=28.6139, longitude=77.2090)
        db.add(campus)
        await db.flush()
        db.add(CampusGeofence(
            institution_id=inst.id, campus_id=campus.id, name="Fence",
            geofence_type="circle", center_latitude=28.6139, center_longitude=77.2090,
            radius_meters=250.0, max_accuracy_meters=100.0, is_active=True,
        ))
        room = Classroom(institution_id=inst.id, campus_id=campus.id, code="R1", name="R1")
        dept = Department(institution_id=inst.id, name="CSE", code="CSE")
        db.add_all([room, dept])
        await db.flush()
        prog = AcademicProgram(institution_id=inst.id, department_id=dept.id, name="BT", code="BT")
        yr = AcademicYear(institution_id=inst.id, name="2026-27", start_date=date(2026, 7, 1), end_date=date(2027, 5, 31))
        db.add_all([prog, yr])
        await db.flush()
        sem = Semester(institution_id=inst.id, academic_year_id=yr.id, program_id=prog.id, number=1, name="S1", start_date=date(2026, 7, 1), end_date=date(2026, 12, 31))
        db.add(sem)
        await db.flush()
        sec = Section(institution_id=inst.id, semester_id=sem.id, name="A")
        db.add(sec)
        db.add(AttendancePolicy(institution_id=inst.id, name="Default", minimum_percentage=75.0, is_default=True))
        await db.flush()

        pw = hash_password("StrongPass123!")
        u_f1 = User(institution_id=inst.id, email="f1@sec.edu", password_hash=pw, full_name="Fac One")
        u_f2 = User(institution_id=inst.id, email="f2@sec.edu", password_hash=pw, full_name="Fac Two")
        u_s1 = User(institution_id=inst.id, email="s1@sec.edu", password_hash=pw, full_name="Stud One")
        db.add_all([u_f1, u_f2, u_s1])
        await db.flush()
        db.add_all([
            UserRole(user_id=u_f1.id, role_id=roles["faculty"].id, institution_id=inst.id),
            UserRole(user_id=u_f2.id, role_id=roles["faculty"].id, institution_id=inst.id),
            UserRole(user_id=u_s1.id, role_id=roles["student"].id, institution_id=inst.id),
        ])
        f1 = Faculty(institution_id=inst.id, user_id=u_f1.id, employee_code="E1", department_id=dept.id)
        f2 = Faculty(institution_id=inst.id, user_id=u_f2.id, employee_code="E2", department_id=dept.id)
        s1 = Student(institution_id=inst.id, user_id=u_s1.id, roll_number="S01", enrollment_number="EN01", department_id=dept.id, program_id=prog.id, semester_id=sem.id, section_id=sec.id, admission_year=2025)
        sub = Subject(institution_id=inst.id, department_id=dept.id, code="AI201", name="ML")
        db.add_all([f1, f2, s1, sub])
        await db.flush()
        off = CourseOffering(institution_id=inst.id, subject_id=sub.id, section_id=sec.id, semester_id=sem.id, classroom_id=room.id)
        db.add(off)
        await db.flush()
        db.add(FacultyAssignment(institution_id=inst.id, faculty_id=f1.id, course_offering_id=off.id))
        db.add(StudentEnrollment(institution_id=inst.id, student_id=s1.id, course_offering_id=off.id))
        await db.commit()
        ids = {"inst_id": str(inst.id), "offering_id": str(off.id)}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://sec") as client:
        yield client, ids, sm
    try:
        os.unlink(tmp.name)
    except OSError:
        pass


async def _tok(client: AsyncClient, email: str) -> str:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPass123!"})
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_unassigned_faculty_denied_and_spoof_vectors_rejected(sec_env):
    client, ids, sm = sec_env
    tf1 = await _tok(client, "f1@sec.edu")
    tf2 = await _tok(client, "f2@sec.edu")
    ts1 = await _tok(client, "s1@sec.edu")

    # Fac 1 opens session
    r_s = await client.post(
        "/api/v1/attendance/sessions",
        headers={"Authorization": f"Bearer {tf1}"},
        json={"course_offering_id": ids["offering_id"], "required_methods": ["gps", "qr"]},
    )
    assert r_s.status_code == 200
    sess_id = r_s.json()["id"]

    # Fac 2 (NOT assigned!) denied QR, records, and close
    assert (await client.get(f"/api/v1/attendance/sessions/{sess_id}/qr", headers={"Authorization": f"Bearer {tf2}"})).status_code == 403
    assert (await client.get(f"/api/v1/attendance/sessions/{sess_id}/records", headers={"Authorization": f"Bearer {tf2}"})).status_code == 403
    assert (await client.post(f"/api/v1/attendance/sessions/{sess_id}/close", headers={"Authorization": f"Bearer {tf2}"})).status_code == 403

    qr_valid = (await client.get(f"/api/v1/attendance/sessions/{sess_id}/qr", headers={"Authorization": f"Bearer {tf1}"})).json()["qr_token"]
    qr_expired, _, _ = sign_qr_token(sess_id, ids["inst_id"], secret_version=1, interval_seconds=30, now_ts=1_600_000_000)

    # 1. Expired challenge rejected (400)
    ch_exp = (await client.post("/api/v1/attendance/challenges", headers={"Authorization": f"Bearer {ts1}"}, json={"attendance_session_id": sess_id})).json()
    async with sm() as db:
        import uuid
        obj = await db.get(VerificationChallenge, uuid.UUID(ch_exp["challenge_id"]))
        obj.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        await db.commit()
    r_exp = await client.post("/api/v1/attendance/verify", headers={"Authorization": f"Bearer {ts1}"}, json={
        "attendance_session_id": sess_id, "challenge_id": ch_exp["challenge_id"], "nonce": ch_exp["nonce"],
        "qr_token": qr_valid, "latitude": 28.6139, "longitude": 77.2090, "accuracy_meters": 15.0,
    })
    assert r_exp.status_code == 400 and "expired" in r_exp.text.lower()

    # 2. Outside campus + mock GPS + expired QR rejected
    ch_bad = (await client.post("/api/v1/attendance/challenges", headers={"Authorization": f"Bearer {ts1}"}, json={"attendance_session_id": sess_id})).json()
    r_bad = await client.post("/api/v1/attendance/verify", headers={"Authorization": f"Bearer {ts1}"}, json={
        "attendance_session_id": sess_id, "challenge_id": ch_bad["challenge_id"], "nonce": ch_bad["nonce"],
        "qr_token": qr_expired, "latitude": 28.7000, "longitude": 77.3000, "accuracy_meters": 10.0, "is_mock_location": True,
    })
    assert r_bad.status_code == 200
    body_bad = r_bad.json()
    assert body_bad["decision"] == "rejected"
    assert "OUTSIDE_CAMPUS_GEOFENCE" in body_bad["reason_codes"]
    assert "MOCK_LOCATION_INDICATOR" in body_bad["reason_codes"]
    assert "QR_EXPIRED" in body_bad["reason_codes"]

    # 3. Replay of consumed challenge rejected (409)
    r_rep = await client.post("/api/v1/attendance/verify", headers={"Authorization": f"Bearer {ts1}"}, json={
        "attendance_session_id": sess_id, "challenge_id": ch_bad["challenge_id"], "nonce": ch_bad["nonce"],
        "qr_token": qr_valid, "latitude": 28.6139, "longitude": 77.2090, "accuracy_meters": 15.0,
    })
    assert r_rep.status_code == 409

    # 4. Concurrent valid submissions with separate challenges -> exactly ONE record persisted!
    ch1 = (await client.post("/api/v1/attendance/challenges", headers={"Authorization": f"Bearer {ts1}"}, json={"attendance_session_id": sess_id})).json()
    ch2 = (await client.post("/api/v1/attendance/challenges", headers={"Authorization": f"Bearer {ts1}"}, json={"attendance_session_id": sess_id})).json()
    res1, res2 = await asyncio.gather(
        client.post("/api/v1/attendance/verify", headers={"Authorization": f"Bearer {ts1}"}, json={
            "attendance_session_id": sess_id, "challenge_id": ch1["challenge_id"], "nonce": ch1["nonce"],
            "qr_token": qr_valid, "latitude": 28.6139, "longitude": 77.2090, "accuracy_meters": 12.0,
        }),
        client.post("/api/v1/attendance/verify", headers={"Authorization": f"Bearer {ts1}"}, json={
            "attendance_session_id": sess_id, "challenge_id": ch2["challenge_id"], "nonce": ch2["nonce"],
            "qr_token": qr_valid, "latitude": 28.6139, "longitude": 77.2090, "accuracy_meters": 12.0,
        }),
    )
    statuses = sorted([res1.status_code, res2.status_code])
    assert statuses == [200, 409], f"Unexpected concurrent statuses: {statuses}"

    async with sm() as db:
        count = (await db.execute(select(func.count(AttendanceRecord.id)))).scalar_one()
        assert count == 1, f"Expected exactly 1 record, got {count}"
