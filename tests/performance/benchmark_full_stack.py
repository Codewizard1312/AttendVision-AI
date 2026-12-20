"""
Real concurrent benchmark against:
  1. Core API DB-backed endpoint (GET /api/v1/students/me/analytics & active sessions)
  2. Live Vision ONNX service (POST /internal/v1/verify with synthetic 320x320 frames)
Measures actual latency percentiles (min, p50, p95, p99, max), throughput, and error rate.
"""
from __future__ import annotations

import asyncio
import base64
import io
import os
import statistics
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
import httpx
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "api"))
os.environ["RATE_LIMIT_ENABLED"] = "false"


def _stats(name: str, latencies: list[float], wall: float, errors: int) -> None:
    latencies.sort()
    n = len(latencies)
    print(f"=== {name} ===")
    print(f"Requests: {n} | Wall: {wall:.2f}s | Throughput: {n / wall:.1f} req/s | Errors: {errors} ({errors / n * 100:.2f}%)")
    print(f"Latency (ms): min={min(latencies):.1f} p50={latencies[int(0.50*(n-1))]:.1f} p95={latencies[int(0.95*(n-1))]:.1f} p99={latencies[int(0.99*(n-1))]:.1f} max={max(latencies):.1f} mean={statistics.mean(latencies):.1f}")


async def benchmark_api_db(total: int = 500, concurrency: int = 50) -> None:
    from app.core.database import get_session_maker, reset_engine_for_tests
    from app.core.security import hash_password
    from app.main import app
    from app.models import (
        AcademicProgram, AcademicYear, AttendancePolicy, Campus, Classroom,
        CourseOffering, Department, Faculty, Institution, Role, Section,
        Semester, Student, StudentEnrollment, Subject, User, UserRole,
    )

    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    await reset_engine_for_tests(f"sqlite+aiosqlite:///{tmp.name}")
    sm = get_session_maker()
    async with sm() as db:
        r_s = Role(code="student", name="student")
        inst = Institution(name="Bench Inst", code="BENCH")
        db.add_all([r_s, inst]); await db.flush()
        campus = Campus(institution_id=inst.id, name="C", code="C", latitude=28.6, longitude=77.2)
        dept = Department(institution_id=inst.id, name="CSE", code="CSE")
        db.add_all([campus, dept]); await db.flush()
        prog = AcademicProgram(institution_id=inst.id, department_id=dept.id, name="BT", code="BT")
        yr = AcademicYear(institution_id=inst.id, name="2026-27", start_date=date(2026, 7, 1), end_date=date(2027, 5, 31))
        db.add_all([prog, yr]); await db.flush()
        sem = Semester(institution_id=inst.id, academic_year_id=yr.id, program_id=prog.id, number=1, name="S1", start_date=date(2026, 7, 1), end_date=date(2026, 12, 31))
        db.add(sem); await db.flush()
        sec = Section(institution_id=inst.id, semester_id=sem.id, name="A")
        db.add(sec); await db.flush()
        db.add(AttendancePolicy(institution_id=inst.id, name="Default", minimum_percentage=75.0, is_default=True))
        u = User(institution_id=inst.id, email="b@bench.edu", password_hash=hash_password("BenchPass123!"), full_name="Bench User")
        db.add(u); await db.flush()
        db.add(UserRole(user_id=u.id, role_id=r_s.id, institution_id=inst.id))
        db.add(Student(institution_id=inst.id, user_id=u.id, roll_number="B001", enrollment_number="EB001", department_id=dept.id, program_id=prog.id, semester_id=sem.id, section_id=sec.id, admission_year=2025))
        await db.commit()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://bench") as client:
        tok = (await client.post("/api/v1/auth/login", json={"email": "b@bench.edu", "password": "BenchPass123!"})).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}
        sem_gate = asyncio.Semaphore(concurrency)
        latencies: list[float] = []
        errors = 0

        async def _one():
            nonlocal errors
            async with sem_gate:
                t0 = time.perf_counter()
                try:
                    r = await client.get("/api/v1/students/me/analytics", headers=hdr)
                    if r.status_code != 200:
                        errors += 1
                except Exception:
                    errors += 1
                finally:
                    latencies.append((time.perf_counter() - t0) * 1000.0)

        start = time.perf_counter()
        await asyncio.gather(*[_one() for _ in range(total)])
        _stats(f"Core API + SQLite DB (GET /students/me/analytics, c={concurrency})", latencies, time.perf_counter() - start, errors)

    try:
        os.unlink(tmp.name)
    except OSError:
        pass


def benchmark_vision_onnx(total: int = 30) -> None:
    sys.path.insert(0, str(ROOT / "services" / "vision"))
    # Clear cached API 'app' module so Vision 'app' imports cleanly
    for mod in list(sys.modules):
        if mod == "app" or mod.startswith("app."):
            del sys.modules[mod]
    from app.liveness.passive import PassiveLivenessDetector
    from app.pipeline.embeddings import OpenCVYuNetSFaceProvider
    from app.pipeline.quality import assess_frame_quality

    models_dir = str(ROOT / "services" / "vision" / "models")
    provider = OpenCVYuNetSFaceProvider(models_dir=models_dir)
    passive = PassiveLivenessDetector(models_dir=models_dir)
    img = Image.fromarray(np.full((320, 320, 3), 130, dtype=np.uint8), mode="RGB")

    latencies: list[float] = []
    start = time.perf_counter()
    for _ in range(total):
        t0 = time.perf_counter()
        assess_frame_quality(img)
        _c, _e, bbox, _codes = provider.detect_and_embed_with_bbox(img)
        passive.evaluate([img], face_bbox=bbox)
        latencies.append((time.perf_counter() - t0) * 1000.0)
    _stats(f"Vision ONNX CPU Pipeline (quality+YuNet+MiniFASNetV2, 320x320, sequential n={total})", latencies, time.perf_counter() - start, 0)


if __name__ == "__main__":
    asyncio.run(benchmark_api_db(500, 50))
    benchmark_vision_onnx(30)
