# Staging Deployment Checklist — AttendVision AI

> **Approval Gate:** Do **not** execute cloud provisioning, public deployment, destructive database operations, or real biometric collection without explicit stakeholder approval.

## 1. Supabase PostgreSQL (Database)
- [ ] Create dedicated **staging** Supabase project (`ap-south-1` / Mumbai recommended for `Asia/Kolkata` institutions).
- [ ] Run Alembic migrations against `SYNC_DATABASE_URL`: `alembic upgrade head`.
- [ ] Apply [rls.sql](../../database/policies/rls.sql) to enable `uuid-ossp`, `vector` (`pgvector`), and tenant isolation RLS policies.
- [ ] Verify automated daily backups and connection pooling (PgBouncer transaction mode).
- [ ] Confirm `ALLOW_DEMO_SEED=false` on staging/production if using non-synthetic accounts.

## 2. Google Cloud Run (Vision + Core API)
- [ ] Store secrets in **Google Secret Manager**: `db-url`, `jwt-secret`, `qr-secret`, `bio-fernet-key`, `vision-internal-key`.
- [ ] Preview commands first (dry run):
  ```powershell
  powershell -ExecutionPolicy Bypass -File infrastructure/cloud/cloudrun-deploy.ps1 -ProjectId <YOUR_GCP_PROJECT>
  ```
- [ ] Confirm `attendvision-vision` deploys with `--no-allow-unauthenticated` and receives traffic only from `attendvision-api` with `X-Internal-API-Key`.
- [ ] Verify `GET https://<api-url>/api/v1/ready` reports `database: "connected"`, `vision_service: "ready"`, and ONNX models loaded.
- [ ] Run `tests/performance/load_test_attendance.py` against staging before sizing CPU/GPU or raising `min-instances`.

## 3. Vercel (Next.js Web Portal)
- [ ] Connect `apps/web` as root directory (`apps/web/vercel.json` sets security headers including `camera=(self), geolocation=(self)`).
- [ ] Set `NEXT_PUBLIC_API_URL=https://<api-url>/api/v1`.
- [ ] Set `CORS_ORIGINS` on Cloud Run API to the exact Vercel staging domain (HTTPS only).
- [ ] Verify `/login`, `/faculty`, `/admin`, `/admin/manage`, `/student`, and `/student/enroll` webcam permission prompts over HTTPS.

## 4. Mobile Staging Builds
- [ ] **Android**: Install Flutter SDK + Android SDK, configure Firebase `google-services.json`, build staging APK/AAB with `--dart-define=API_BASE_URL=https://<api-url>/api/v1`.
- [ ] **iOS**: Requires **macOS + Xcode** (or hosted macOS CI runner), Apple Developer signing certificate, provisioning profile, APNs key, and TestFlight upload.
