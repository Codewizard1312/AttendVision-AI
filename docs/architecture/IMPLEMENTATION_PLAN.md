# 17-Phase Implementation Plan

1. Phase 1: Requirements, architecture, threat model, ER diagram, API contracts, repo init
2. Phase 2: Database schema (46 tables), Alembic migrations, RLS policies, JWT auth & RBAC
3. Phase 3: Institution, student, faculty, academic CRUD & CSV import
4. Phase 4: Timetable, calendar & attendance session engine + rotating HMAC QR
5. Phase 5: Faculty, HOD & Admin Next.js web portals + design tokens
6. Phase 6: Flutter Android/iOS application (source, screens, Riverpod, GoRouter, release configs)
7. Phase 7: Facial enrollment & 1:1 identity verification (`services/vision` + encrypted templates)
8. Phase 8: Passive & active liveness detection + replay protection + attack evaluation metrics
9. Phase 9: GPS geofencing (Haversine + polygon) & classroom QR/BLE proximity
10. Phase 10: Unified atomic verification engine (`/api/v1/attendance/verify`)
11. Phase 11: Analytics (75% default), CSV/Excel/PDF exports, notifications & workers
12. Phase 12: Security hardening, rate limits, redacting structured logs, privacy & deletion controls
13. Phase 13: Integration, RBAC, tenant isolation, concurrency, anti-spoofing & load tests
14. Phase 14: Docker, Compose & Cloud Run/Vercel/Supabase staging manifests (user approval gate)
15. Phase 15: Android & iOS release preparation docs & configs
16. Phase 16: Production readiness checklist (user approval gate)
17. Phase 17: GitHub Actions CI/CD, README, user guides & final handover
