# AttendVision AI

Enterprise-grade, multi-tenant college attendance management platform combining **live 1:1 facial verification**, **multi-layer anti-spoofing**, **foreground GPS geofencing**, **rotating HMAC-signed classroom QR challenges**, **strict RBAC & tenant isolation**, and **analytics/exports** across Flutter mobile (Android & iOS), Next.js 15 web portals, FastAPI backend, an independent Computer Vision ONNX service, and Supabase PostgreSQL + pgvector.

## Live Cloud Deployment (₹0 Free-Tier Stack)

| Layer | Live URL | Platform |
|---|---|---|
| **Web Portal** (Admin, HOD, Faculty, Student, Live Camera) | https://attend-vision-ai-five.vercel.app | Vercel Hobby (auto-deploys from `main`) |
| **Core API** (FastAPI + OpenAPI Docs) | https://attendvision-api.onrender.com/docs | Render Free Docker |
| **API Readiness** | https://attendvision-api.onrender.com/api/v1/ready | Render Free Docker |
| **Vision ONNX Service** (protected by internal API key) | https://attendvision-vision.onrender.com/ready | Render Free Docker (147.9 MB RSS) |
| **Database** (46 tables, `pgvector 0.8.2`, RLS on 46/46 tables) | Supabase `ap-south-1` (Mumbai) | Supabase Free Tier |

> **Free-tier note:** Render Free services sleep after 15 min idle (~30–60s wake-up on the first request). The login page automatically sends a silent wake-up ping to `/api/v1/health`.

## Architecture

```mermaid
flowchart LR
    Web["Next.js 15 Portal (Vercel)"] -->|HTTPS + JWT + CORS| API["FastAPI Core API (Render)"]
    Mobile["Flutter Android / iOS App"] -->|HTTPS + JWT| API
    API -->|X-Internal-API-Key + TLS| Vision["Vision ONNX Service (Render)"]
    API -->|SQLAlchemy Async / Session Pooler| DB[("Supabase PostgreSQL 17 + pgvector + RLS")]
    Vision -->|CPU ONNX| Models["YuNet + SFace (MIT) · MiniFASNetV2 (Apache 2.0)"]
```

## Verified Features & Security Controls

- **Strict Multi-Tenant Isolation & RBAC**: `institution_id` scoping on all tenant entities, server-side role checks, and PostgreSQL RLS enabled across all 46 public tables.
- **Consent-Gated 1:1 Biometrics**: No mass surveillance or 1:N classroom scanning. Raw facial frames are discarded immediately after processing; templates are Fernet-encrypted at rest. Approved non-biometric attendance alternatives are supported without penalty.
- **Commercially Permissible Model Stack**:
  - OpenCV Zoo **YuNet + SFace** (**MIT**) — face detection & 128-d embedding
  - Minivision **MiniFASNetV2** (**Apache 2.0**, SHA-256 verified) — passive anti-spoofing (`2.7x` bbox crop, BGR `[0, 255]`, class index `1` = live)
  - **ArcFaceAdapter** — interface only (InsightFace default zoo weights are non-commercial and excluded)
- **Multi-Layer Verification**: trusted in-app/webcam live capture (no gallery upload), single-use nonce challenges, `Idempotency-Key`, unique `(student_id, attendance_session_id)` DB constraint, Haversine/polygon GPS geofencing + mock-location risk flags, rotating HMAC-SHA256 classroom QR codes, audited manual overrides with mandatory reasons, and CSV/XLSX/PDF report exports.
- **CI/CD (`.github/workflows/ci.yml`)**: All 4 jobs passing on `main` (Node 24-compatible actions `v7`/`v6`):
  - `secret-scan` (full-history Gitleaks scan)
  - `backend-and-vision-tests` (10 Vision ONNX tests + 6 Core API E2E/security/concurrency tests)
  - `web-build` (TypeScript + Next.js production build)
  - `flutter-check` (`flutter pub get`, `flutter analyze`, `flutter test`)
- **Android APK Build**: Trigger via GitHub Actions → **Build Android APK** (`android-apk.yml`) with your API base URL; download the `attendvision-android-apk` artifact.
- **iOS Build**: Requires macOS/Xcode (or hosted macOS runner such as Codemagic) + Apple Developer signing ($99/yr).

## Synthetic Demo Accounts

Synthetic accounts exist for **demonstration only** — never upload real student biometric data to free public demo endpoints. Credentials are managed securely outside Git (ask the repository owner for the demo password).

- Admin: `admin@demo.attendvision.edu`
- HOD: `hod@demo.attendvision.edu`
- Faculty: `faculty@demo.attendvision.edu`
- Student: `student@demo.attendvision.edu`
- Student (Non-Biometric): `student2@demo.attendvision.edu`

## Local Quick Start (Windows PowerShell)

```powershell
Copy-Item .env.example .env
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r services/api/requirements.txt -r services/vision/requirements-cv.txt
powershell -ExecutionPolicy Bypass -File infrastructure/scripts/download_models.ps1
powershell -ExecutionPolicy Bypass -File infrastructure/scripts/start_local.ps1
```

See [START_HERE_STEP_BY_STEP.md](docs/START_HERE_STEP_BY_STEP.md), [USER_MANUAL.md](docs/user-guides/USER_MANUAL.md), and [TEST_REPORT.md](docs/TEST_REPORT.md) for full details.

## Known Limitations

- Software-only anti-spoofing cannot guarantee 100% immunity to high-end 3D masks, deepfakes, or virtual camera injection.
- Thresholds still require calibration against an authorized real face + presentation-attack validation dataset via `tests/anti-spoofing/evaluate_pad.py`.
- Preliminary 500-request benchmarks were run locally against SQLite + CPU ONNX; staging PostgreSQL burst load testing should be completed before large campus rollout.
- No screenshots are checked into Git (binary images are ignored for repo hygiene); capture live screenshots directly from the Vercel deployment URL above.
