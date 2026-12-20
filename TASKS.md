# AttendVision AI — Progress Checklist

Legend: `[x]` Done & verified | `[~]` Implemented (external SDK/weights/approval pending) | `[ ]` Pending

## Phase 1: Requirements, Architecture, Threat Model & Repo Setup
- [x] Monorepo structure & Git initialization
- [x] PRD, Architecture + verified model licensing, 17-phase plan
- [x] ER Diagram (45 app tables + alembic_version), API Contracts, Threat Model, Privacy Draft, Deployment Strategy, Runbooks
- [x] `.gitignore`, `.env.example`, `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`

## Phase 2: Database, Migrations & Authentication
- [x] All 45 SQLAlchemy models with tenant isolation & unique constraints
- [x] Alembic configuration + PostgreSQL RLS & pgvector SQL (`database/policies/rls.sql`)
- [x] Auth (Argon2id, JWT access + refresh rotation, RBAC, tenant enforcement)
- [x] Synthetic demo seed script verified (`database/seeds/seed_demo.py`)

## Phase 3: Institution, Student, Faculty & Academic Management
- [x] Admin CRUD APIs & CSV student import validator

## Phase 4: Timetable & Attendance Session Engine
- [x] Timetables, session lifecycle (`start`/`pause`/`close`), rotating HMAC-SHA256 QR

## Phase 5: Faculty & Administration Web Portals
- [x] Design tokens (`packages/design-tokens/tokens.json`)
- [x] Next.js 15.5.12 App Router portal (Login, Faculty Live QR/Override, Admin & HOD Analytics/Security, Student Overview)
- [x] TypeScript `tsc --noEmit` & production `next build` verified (8/8 routes)

## Phase 6: Flutter Android & iOS Application
- [x] Complete Flutter/Dart app verified with Flutter 3.32.8 (`flutter pub get`, `flutter analyze`: 0 issues, `flutter test`: passed); Android Studio/SDK needed only for APK/AAB build

## Phase 7: Facial Enrollment & Identity Verification
- [x] Independent `services/vision` FastAPI service, quality checks, consent-gated enrollment, Fernet template encryption, versioning & deletion
- [x] OpenCV YuNet/SFace (MIT) + MiniFASNetV2 (Apache 2.0, SHA-256 verified) ONNX weights installed & `opencv-python-headless`/`onnxruntime` verified (10/10 vision tests passing)

## Phase 8: Passive & Active Liveness Detection
- [x] MiniFASNetV2 (Apache 2.0) adapter + honest unloaded-weights detection + active challenge verifier + ISO/IEC 30107-3 metrics calculator

## Phase 9: GPS Geofencing & Classroom Proximity
- [x] Haversine circular + polygon geofencing, accuracy/freshness/mock-location risk scoring, QR & BLE proximity verification

## Phase 10: Unified Attendance Verification Engine
- [x] Atomic `/api/v1/attendance/verify`, idempotency keys, replay protection, risk scoring, manual override + immutable audit trail

## Phase 11: Analytics, Notifications & Reports
- [x] 75% shortage calculator, real CSV/XLSX/PDF exports, notifications API/preferences, background worker verified

## Phase 12: Security Hardening & Privacy Controls
- [x] Security headers, request IDs, sliding-window rate limiter, structured redacting logs, audit logs, deletion requests, non-biometric alternative

## Phase 13: Integration, Security, Performance & Anti-Spoofing Testing
- [x] Vision pytest (8/8 passed) & API E2E pytest (5/5 passed)
- [x] Preliminary ASGI benchmark (500 health reqs, c=50, 383.5 req/s, 0 errors) & `docs/TEST_REPORT.md`
- [ ] Full staging load test with PostgreSQL + ONNX CV models + real PAD validation dataset

## Phase 14: Staging Deployment
- [x] Dockerfiles (`api`, `vision`, `web`) & `docker-compose.yml`
- [ ] Live cloud provisioning/deployment (awaiting explicit user approval)

## Phase 15: Android & iOS Release Preparation
- [~] Android `AndroidManifest.xml` (foreground location only) & iOS `Info.plist` prepared — release keystore/APK/AAB and macOS/Xcode TestFlight build pending

## Phase 16: Production Readiness Review
- [ ] Stakeholder sign-off, legal privacy review, secret rotation & load test sign-off

## Phase 17: GitHub & Handover
- [x] GitHub Actions CI/CD workflow (`.github/workflows/ci.yml`), `README.md`, `TASKS.md`, `docs/TEST_REPORT.md`
- [ ] Push to authorized remote GitHub repository (when remote URL provided & approved)
