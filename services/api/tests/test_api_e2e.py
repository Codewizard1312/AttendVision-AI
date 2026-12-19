from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

API_DIR = str(Path(__file__).resolve().parents[1])
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

os.environ["RATE_LIMIT_ENABLED"] = "false"

from app.core.database import get_session_maker, reset_engine_for_tests
from app.core.security import decrypt_biometric_embedding, encrypt_biometric_embedding, hash_password, sign_qr_token, verify_qr_token
from app.main import app
from app.models import (
    AcademicProgram, AcademicYear, AttendancePolicy, Campus, CampusGeofence,
    Classroom, CourseOffering, Department, Faculty, FacultyAssignment,
    Institution, Role, Section, Semester, Student, StudentEnrollment,
    Subject, User, UserRole,
)
from app.services.analytics import calculate_attendance_stats
from app.services.geofence import evaluate_location_against_geofences, haversine_distance_meters, point_in_polygon


@pytest_asyncio.fixture
async def seeded_client():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    await reset_engine_for_tests(f"sqlite+aiosqlite:///{tmp.name}")
    sm = get_session_maker()

    async with sm() as db:
        roles = {}
        for code in ("super_admin", "college_admin", "hod", "faculty", "student"):
            r = Role(code=code, name=code)
            db.add(r)
            await db.flush()
            roles[code] = r

        inst_a = Institution(name="Inst A", code="INST-A")
        inst_b = Institution(name="Inst B", code="INST-B")
        db.add_all([inst_a, inst_b])
        await db.flush()

        campus_a = Campus(institution_id=inst_a.id, name="Campus A", code="CA", latitude=28.6139, longitude=77.2090)
        db.add(campus_a)
        await db.flush()
        db.add(CampusGeofence(
            institution_id=inst_a.id, campus_id=campus_a.id, name="Circle A",
            geofence_type="circle", center_latitude=28.6139, center_longitude=77.2090,
            radius_meters=300.0, max_accuracy_meters=100.0, is_active=True,
        ))
        room_a = Classroom(institution_id=inst_a.id, campus_id=campus_a.id, code="R101", name="Room 101")
        dept_a = Department(institution_id=inst_a.id, name="CSE", code="CSE")
        dept_b = Department(institution_id=inst_b.id, name="ECE", code="ECE")
        db.add_all([room_a, dept_a, dept_b])
        await db.flush()

        prog_a = AcademicProgram(institution_id=inst_a.id, department_id=dept_a.id, name="BTech", code="BT")
        yr_a = AcademicYear(institution_id=inst_a.id, name="2026-27", start_date=date(2026, 7, 1), end_date=date(2027, 5, 31))
        db.add_all([prog_a, yr_a])
        await db.flush()
        sem_a = Semester(institution_id=inst_a.id, academic_year_id=yr_a.id, program_id=prog_a.id, number=1, name="Sem 1", start_date=date(2026, 7, 1), end_date=date(2026, 12, 31))
        db.add(sem_a)
        await db.flush()
        sec_a = Section(institution_id=inst_a.id, semester_id=sem_a.id, name="A")
        db.add(sec_a)
        db.add(AttendancePolicy(institution_id=inst_a.id, name="Default", minimum_percentage=75.0, is_default=True))
        await db.flush()

        pw = hash_password("TestPass123!")
        u_admin_a = User(institution_id=inst_a.id, email="admin@a.edu", password_hash=pw, full_name="Admin A")
        u_admin_b = User(institution_id=inst_b.id, email="admin@b.edu", password_hash=pw, full_name="Admin B")
        u_fac_a = User(institution_id=inst_a.id, email="fac@a.edu", password_hash=pw, full_name="Faculty A")
        u_stud_a = User(institution_id=inst_a.id, email="stud@a.edu", password_hash=pw, full_name="Student A")
        db.add_all([u_admin_a, u_admin_b, u_fac_a, u_stud_a])
        await db.flush()

        db.add_all([
            UserRole(user_id=u_admin_a.id, role_id=roles["college_admin"].id, institution_id=inst_a.id),
            UserRole(user_id=u_admin_b.id, role_id=roles["college_admin"].id, institution_id=inst_b.id),
            UserRole(user_id=u_fac_a.id, role_id=roles["faculty"].id, institution_id=inst_a.id),
            UserRole(user_id=u_stud_a.id, role_id=roles["student"].id, institution_id=inst_a.id),
        ])

        fac_a = Faculty(institution_id=inst_a.id, user_id=u_fac_a.id, employee_code="F1", department_id=dept_a.id)
        stud_a = Student(institution_id=inst_a.id, user_id=u_stud_a.id, roll_number="R001", enrollment_number="E001", department_id=dept_a.id, program_id=prog_a.id, semester_id=sem_a.id, section_id=sec_a.id, admission_year=2025)
        sub_a = Subject(institution_id=inst_a.id, department_id=dept_a.id, code="AI101", name="Intro AI")
        db.add_all([fac_a, stud_a, sub_a])
        await db.flush()

        off_a = CourseOffering(institution_id=inst_a.id, subject_id=sub_a.id, section_id=sec_a.id, semester_id=sem_a.id, classroom_id=room_a.id)
        db.add(off_a)
        await db.flush()
        db.add(FacultyAssignment(institution_id=inst_a.id, faculty_id=fac_a.id, course_offering_id=off_a.id))
        db.add(StudentEnrollment(institution_id=inst_a.id, student_id=stud_a.id, course_offering_id=off_a.id))
        await db.commit()

        ids = {
            "offering_id": str(off_a.id),
            "student_id": str(stud_a.id),
            "dept_a_id": str(dept_a.id),
            "dept_b_id": str(dept_b.id),
        }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, ids

    try:
        os.unlink(tmp.name)
    except OSError:
        pass


async def _login(client: AsyncClient, email: str, password: str = "TestPass123!") -> str:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_biometric_encryption_roundtrip():
    vec = [0.123, -0.456, 0.789] * 42 + [0.11, 0.22]
    enc = encrypt_biometric_embedding(vec)
    assert isinstance(enc, bytes)
    dec = decrypt_biometric_embedding(enc)
    assert len(dec) == len(vec)
    assert abs(dec[0] - vec[0]) < 1e-6


def test_qr_hmac_signing_and_expiry():
    tok, win, _exp = sign_qr_token("sess-1", "inst-1", secret_version=1, interval_seconds=30, now_ts=1_700_000_000)
    ok, code, _ = verify_qr_token(tok, "sess-1", "inst-1", expected_secret_version=1, now_ts=1_700_000_010)
    assert ok is True and code == "QR_VALID"

    ok_exp, code_exp, _ = verify_qr_token(tok, "sess-1", "inst-1", expected_secret_version=1, now_ts=1_700_000_200)
    assert ok_exp is False and code_exp == "QR_EXPIRED"

    ok_tenant, code_tenant, _ = verify_qr_token(tok, "sess-1", "inst-OTHER", expected_secret_version=1, now_ts=1_700_000_010)
    assert ok_tenant is False and code_tenant == "QR_TENANT_MISMATCH"


def test_geofence_haversine_polygon_and_mock():
    assert haversine_distance_meters(28.6139, 77.2090, 28.6139, 77.2090) < 0.01
    square = [[28.60, 77.20], [28.62, 77.20], [28.62, 77.22], [28.60, 77.22]]
    assert point_in_polygon(28.61, 77.21, square) is True
    assert point_in_polygon(28.70, 77.21, square) is False

    class FakeGF:
        id = "00000000-0000-0000-0000-000000000001"
        is_active = True
        geofence_type = "circle"
        center_latitude = 28.6139
        center_longitude = 77.2090
        radius_meters = 300.0
        polygon_coords = None
        max_accuracy_meters = 100.0

    inside = evaluate_location_against_geofences(28.6140, 77.2091, 20.0, datetime.now(timezone.utc), False, [FakeGF()])
    assert inside.passed is True

    outside = evaluate_location_against_geofences(28.6500, 77.2500, 20.0, datetime.now(timezone.utc), False, [FakeGF()])
    assert outside.passed is False and "OUTSIDE_CAMPUS_GEOFENCE" in outside.risk_flags

    mocked = evaluate_location_against_geofences(28.6140, 77.2091, 10.0, datetime.now(timezone.utc), True, [FakeGF()])
    assert mocked.passed is False and "MOCK_LOCATION_INDICATOR" in mocked.risk_flags


def test_shortage_analytics_math():
    st = calculate_attendance_stats(["present"] * 6 + ["absent"] * 4, minimum_percentage=75.0)
    assert st.percentage == 60.0
    assert st.is_shortage is True
    assert st.classes_needed_for_target == 6  # (6+6)/(10+6) = 12/16 = 75%

    good = calculate_attendance_stats(["present"] * 9 + ["absent"] * 1, minimum_percentage=75.0)
    assert good.percentage == 90.0
    assert good.is_shortage is False
    assert good.classes_can_miss == 2  # 9/12 = 75%


@pytest.mark.asyncio
async def test_health_auth_rbac_tenant_isolation_and_full_attendance_flow(seeded_client):
    client, ids = seeded_client

    h = await client.get("/api/v1/health")
    assert h.status_code == 200
    assert "X-Request-ID" in h.headers

    # Login all roles
    tok_admin_a = await _login(client, "admin@a.edu")
    tok_admin_b = await _login(client, "admin@b.edu")
    tok_fac_a = await _login(client, "fac@a.edu")
    tok_stud_a = await _login(client, "stud@a.edu")

    # RBAC: student cannot access admin endpoints
    r_rbac = await client.get("/api/v1/admin/students", headers={"Authorization": f"Bearer {tok_stud_a}"})
    assert r_rbac.status_code == 403

    # Tenant isolation: Inst B admin cannot see Inst A departments
    r_depts_b = await client.get("/api/v1/admin/departments", headers={"Authorization": f"Bearer {tok_admin_b}"})
    assert r_depts_b.status_code == 200
    codes_b = [d["code"] for d in r_depts_b.json()["items"]]
    assert "ECE" in codes_b and "CSE" not in codes_b

    # Faculty creates active session (gps + qr only for deterministic test without ONNX weights)
    r_sess = await client.post(
        "/api/v1/attendance/sessions",
        headers={"Authorization": f"Bearer {tok_fac_a}"},
        json={"course_offering_id": ids["offering_id"], "required_methods": ["gps", "qr"], "start_immediately": True},
    )
    assert r_sess.status_code == 200, r_sess.text
    sess_id = r_sess.json()["id"]

    # Rotating QR token (faculty only)
    r_qr_stud = await client.get(f"/api/v1/attendance/sessions/{sess_id}/qr", headers={"Authorization": f"Bearer {tok_stud_a}"})
    assert r_qr_stud.status_code == 403
    r_qr = await client.get(f"/api/v1/attendance/sessions/{sess_id}/qr", headers={"Authorization": f"Bearer {tok_fac_a}"})
    assert r_qr.status_code == 200
    qr_token = r_qr.json()["qr_token"]

    # Student requests single-use challenge
    r_ch = await client.post(
        "/api/v1/attendance/challenges",
        headers={"Authorization": f"Bearer {tok_stud_a}"},
        json={"attendance_session_id": sess_id},
    )
    assert r_ch.status_code == 200
    ch = r_ch.json()

    # Valid attendance verify (with Idempotency-Key)
    r_ver = await client.post(
        "/api/v1/attendance/verify",
        headers={"Authorization": f"Bearer {tok_stud_a}", "Idempotency-Key": "idem-001"},
        json={
            "attendance_session_id": sess_id,
            "challenge_id": ch["challenge_id"],
            "nonce": ch["nonce"],
            "qr_token": qr_token,
            "latitude": 28.61395,
            "longitude": 77.20905,
            "accuracy_meters": 15.0,
            "is_mock_location": False,
        },
    )
    assert r_ver.status_code == 200, r_ver.text
    assert r_ver.json()["decision"] == "approved"
    assert r_ver.json()["status"] == "present"

    # Idempotent replay returns same outcome safely
    r_idem = await client.post(
        "/api/v1/attendance/verify",
        headers={"Authorization": f"Bearer {tok_stud_a}", "Idempotency-Key": "idem-001"},
        json={
            "attendance_session_id": sess_id,
            "challenge_id": ch["challenge_id"],
            "nonce": ch["nonce"],
            "qr_token": qr_token,
            "latitude": 28.61395,
            "longitude": 77.20905,
            "accuracy_meters": 15.0,
        },
    )
    assert r_idem.status_code == 200
    assert r_idem.json()["idempotent_replay"] is True

    # Duplicate submission without idempotency key is rejected (409)
    r_dup = await client.post(
        "/api/v1/attendance/verify",
        headers={"Authorization": f"Bearer {tok_stud_a}"},
        json={
            "attendance_session_id": sess_id,
            "challenge_id": ch["challenge_id"],
            "nonce": ch["nonce"],
            "qr_token": qr_token,
        },
    )
    assert r_dup.status_code == 409

    # Faculty manual override with mandatory reason -> audit log recorded
    r_ov = await client.post(
        "/api/v1/attendance/manual-override",
        headers={"Authorization": f"Bearer {tok_fac_a}"},
        json={"attendance_session_id": sess_id, "student_id": ids["student_id"], "new_status": "late", "reason": "Verified student arrived during grace window"},
    )
    assert r_ov.status_code == 200
    assert r_ov.json()["previous_status"] == "present"
    assert r_ov.json()["new_status"] == "late"

    # Exports: CSV, XLSX, PDF all return valid binary payloads
    for fmt in ("csv", "xlsx", "pdf"):
        r_exp = await client.post(
            "/api/v1/reports/export",
            headers={"Authorization": f"Bearer {tok_admin_a}"},
            json={"report_type": "attendance_summary", "export_format": fmt},
        )
        assert r_exp.status_code == 200
        assert len(r_exp.content) > 50

    # Consent-gated biometric enrollment: blocked without consent
    r_no_consent = await client.post("/api/v1/biometrics/enrollment/start", headers={"Authorization": f"Bearer {tok_stud_a}"})
    assert r_no_consent.status_code == 403

    r_consent = await client.post(
        "/api/v1/biometrics/privacy-consent",
        headers={"Authorization": f"Bearer {tok_stud_a}"},
        json={"consent_given": True, "alternative_requested": False},
    )
    assert r_consent.status_code == 200

    r_start = await client.post("/api/v1/biometrics/enrollment/start", headers={"Authorization": f"Bearer {tok_stud_a}"})
    assert r_start.status_code == 200

    r_del = await client.delete("/api/v1/biometrics/templates/me", headers={"Authorization": f"Bearer {tok_stud_a}"})
    assert r_del.status_code == 200
    assert r_del.json()["non_biometric_approved"] is True
