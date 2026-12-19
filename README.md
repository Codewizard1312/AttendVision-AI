# AttendVision AI

Enterprise-grade, multi-tenant college attendance management platform combining **live 1:1 facial verification**, **multi-layer anti-spoofing**, **foreground GPS geofencing**, **rotating HMAC-signed classroom QR challenges**, **strict RBAC & tenant isolation**, and **analytics/exports** across Flutter mobile (Android & iOS), Next.js web portals (Faculty, HOD, Admin, Student), FastAPI backend, and an independent Computer Vision service.

## Repository Structure

```
AttendanceAI/
├── apps/
│   ├── mobile/          # Flutter Android & iOS app (Riverpod, GoRouter, Dio)
│   └── web/             # Next.js App Router portals (Faculty, HOD, Admin, Student)
├── services/
│   ├── api/             # FastAPI Core API (45 ORM tables, Auth/RBAC, Geofencing, QR, Exports)
│   ├── vision/          # Independent CV service (quality, YuNet/SFace MIT, MiniFASNet, active liveness)
│   └── workers/         # Maintenance worker (shortage alerts, expired challenge cleanup)
├── packages/
│   └── design-tokens/   # Shared design system tokens
├── database/
│   ├── migrations/      # Alembic configuration
│   ├── policies/rls.sql # PostgreSQL + pgvector + Row-Level Security policies
│   └── seeds/           # Synthetic demo seeder (local dev only)
├── infrastructure/
│   ├── docker/          # Dockerfiles for API, Vision, Web
│   └── scripts/         # Model download helper (commercially safe MIT weights only)
├── tests/performance/   # Async concurrent burst load-test script (target 500 reqs)
├── docs/                # PRD, Architecture, ER Diagram, API Contracts, Threat Model, Privacy, Runbooks
└── .github/workflows/   # CI/CD pipeline (pytest, Next.js build, Flutter analyze, secret scan)
```

## Verified Model Licensing

- **Default Detector & Embedder**: OpenCV Zoo **YuNet + SFace** (`MIT` — commercial use permitted).
- **ArcFace Adapter**: Interface only (`ArcFaceAdapter`). InsightFace default pretrained weights (`buffalo_l`, `antelopev2`) are **non-commercial research-only** and are **not** bundled or enabled.
- **Landmarks / Active Liveness**: MediaPipe Face Landmarker (`Apache 2.0` — geometry/blink/pose only, no surveillance).
- **Passive Anti-Spoofing**: MiniFASNetV2 (`Apache 2.0` — Minivision Silent-Face-Anti-Spoofing).

## Quick Start (Windows PowerShell — Lightweight Mode, 8 GB RAM Friendly)

```powershell
# 1. Copy environment template
Copy-Item .env.example .env

# 2. Install Python dependencies (uv recommended)
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r services/api/requirements.txt numpy pillow

# 3. Run automated tests
.venv\Scripts\pytest.exe services/vision/tests -v
.venv\Scripts\pytest.exe services/api/tests -v

# 4. Seed synthetic local demo data
$env:APP_ENV="development"; $env:ALLOW_DEMO_SEED="true"
.venv\Scripts\python.exe database/seeds/seed_demo.py

# 5. Start Vision Service & Core API (separate terminals)
.venv\Scripts\uvicorn.exe app.main:app --app-dir services/vision --port 8001 --reload
.venv\Scripts\uvicorn.exe app.main:app --app-dir services/api --port 8000 --reload

# 6. Start Web Portal
cd apps/web
npm.cmd install
npm.cmd run dev
```

## Known Security & Platform Limitations

- Software-only liveness detectors cannot guarantee 100% protection against high-end 3D masks, deepfakes, or virtual camera injection; high-risk attempts route to manual review.
- QR codes can be relayed and BLE beacons can be manipulated; proximity signals are always combined with live facial + GPS verification.
- GPS mock-location flags are heuristic indicators, not infallible proof.
- iOS compilation, signing, and TestFlight uploads require macOS/Xcode (or a hosted macOS runner) and an Apple Developer account.
- Public cloud provisioning, deployment, and real biometric collection require explicit stakeholder approval.
