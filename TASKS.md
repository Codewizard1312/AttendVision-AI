# AttendVision AI — Progress Checklist

Legend: `[x]` Done & verified | `[~]` Implemented (external SDK/cloud approval pending) | `[ ]` Pending

## Phase 1: Requirements, Architecture, Threat Model & Repo Setup
- [x] Monorepo structure & Git initialization
- [x] PRD, Architecture + verified model licensing, 17-phase plan
- [x] ER Diagram (45 app tables + alembic_version), API Contracts, Threat Model, Privacy Draft, Deployment Strategy, Runbooks
- [x] `.gitignore`, `.env.example`, `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`

## Phase 2: Database, Migrations & Authentication
- [ ] All 45 SQLAlchemy models with tenant isolation & unique constraints
- [ ] Alembic setup & initial migration + PostgreSQL RLS (`database/policies/rls.sql`)
- [ ] Auth (Argon2/bcrypt, JWT access + refresh rotation, RBAC, tenant enforcement)
- [ ] Synthetic demo seed script (`database/seeds/seed_demo.py`)

## Phase 3: Institution, Student, Faculty & Academic Management
- [ ] Admin CRUD APIs & CSV bulk student import

## Phase 4: Timetable & Attendance Session Engine
- [ ] Timetables, calendar, holidays, session lifecycle, rotating HMAC QR

## Phase 5: Faculty & Administration Web Portals
- [ ] Design tokens (`packages/design-tokens`)
- [ ] Next.js App Router portal (Auth, Faculty, HOD, Admin, Student) + build verified

## Phase 6: Flutter Android & iOS Application
- [ ] Complete Flutter/Dart app source + Android/iOS release configs

## Phase 7: Facial Enrollment & Identity Verification
- [ ] Independent `services/vision` FastAPI service (quality checks, YuNet/SFace ONNX + ArcFace adapter)
- [ ] Consent-gated enrollment, Fernet encryption, versioning, deletion

## Phase 8: Passive & Active Liveness Detection
- [ ] MiniFASNet passive anti-spoofing adapter + active challenge verifier + attack metrics harness

## Phase 9: GPS Geofencing & Classroom Proximity
- [ ] Haversine + polygon geofencing, freshness/accuracy/mock risk, QR/BLE proximity

## Phase 10: Unified Attendance Verification Engine
- [ ] Atomic `/api/v1/attendance/verify`, idempotency, risk scoring, manual override

## Phase 11: Analytics, Notifications & Reports
- [ ] 75% shortage calculator, CSV/Excel/PDF export, notifications & background worker

## Phase 12: Security Hardening & Privacy Controls
- [ ] Security headers, rate limiting, redacting logs, audit logs, deletion workflow

## Phase 13: Integration, Security, Performance & Anti-Spoofing Testing
- [ ] Passing pytest suites (API + Vision + RBAC + tenant isolation + concurrency + anti-spoofing metrics)
- [ ] Load test script (target 500 concurrent) + honest test report

## Phase 14: Staging Deployment
- [ ] Dockerfiles, `docker-compose.yml`, Cloud Run/Vercel/Supabase configs (approval gate for live deploy)

## Phase 15: Android & iOS Release Preparation
- [ ] Android Gradle/signing/Firebase & iOS Info.plist/APNs/TestFlight configs

## Phase 16: Production Readiness Review
- [ ] Checklist & approval gate documented

## Phase 17: GitHub & Handover
- [ ] GitHub Actions CI/CD workflows, `README.md`, user guides & final commits
