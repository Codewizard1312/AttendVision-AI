# Test & Evaluation Report — AttendVision AI

**Date:** 2026-12-19 | **Environment:** Windows, Python 3.14.10 (`uv`), Node v25.9.0

## 1. Automated Test Results (Actual)

| Suite | Command | Result |
|---|---|---|
| Vision Service (`services/vision/tests`) | `.venv\Scripts\pytest.exe services/vision/tests -v` | **8 passed, 0 failed** (0.31s) |
| Core API E2E (`services/api/tests`) | `.venv\Scripts\pytest.exe services/api/tests -v` | **5 passed, 0 failed** (13.89s) |
| Web TypeScript Check (`apps/web`) | `npm.cmd run lint` (`tsc --noEmit`) | **Passed (0 errors)** |
| Web Production Build (`apps/web`) | `npm.cmd run build` (Next.js 15.5.12) | **Passed (8/8 static routes built)** |
| Demo Seed & Worker Smoke Test | `seed_demo.py` + `services/workers/app/main.py` | **Passed** (`shortage_alerts=1` detected) |

### Key Verified Scenarios
- Biometric Fernet encryption/decryption roundtrip.
- HMAC-SHA256 rotating QR signing, valid window check, expiry rejection, tenant mismatch rejection.
- Haversine circular geofence, polygon containment, outside-campus rejection, mock-location risk rejection.
- Shortage analytics math (6/10 = 60% -> 6 needed for 75%; 9/10 = 90% -> 2 safe to miss).
- Auth login, RBAC (student denied admin endpoints with 403), cross-institution tenant isolation (Inst B admin cannot view Inst A departments).
- Active session creation, faculty-only QR issuance, single-use challenge issuance, unified `/attendance/verify`, `Idempotency-Key` replay safety, duplicate submission rejection (409), audited manual override.
- Consent-gated biometric enrollment (403 without consent) & self-service template deletion enabling non-biometric alternative.
- CSV, Excel (`.xlsx`), and PDF report export generation.
- Frame quality checks (blur, low light, overexposure, low contrast, resolution), active challenge sequence + timestamp ordering + accessible alternative, honest unloaded-weights reporting, model license registry flagging ArcFace default weights as non-commercial, ISO/IEC 30107-3 PAD metric calculation (FAR/FRR/APCER/BPCER/ACER/FTAR).

## 2. Preliminary Local Benchmark (NOT a full CV+DB production load test)

- **Endpoint:** `GET /api/v1/health` via in-process `httpx.ASGITransport`
- **Load:** 500 requests, concurrency = 50
- **Measured Result:** `wall=1.304s | 383.5 req/s | errors=0`
- **Latency (ms):** `min=20.59 | p50=66.23 | p95=116.56 | p99=137.57 | max=245.69 | mean=68.13`

> Note: Full end-to-end attendance submission throughput under 500 concurrent requests **with PostgreSQL + ONNX face detection/embedding + MiniFASNet inference** has **not** yet been benchmarked and must be measured in staging before claiming production scalability.

## 3. Unresolved Items & External Prerequisites
1. **ONNX model weights**: Run `infrastructure/scripts/download_models.ps1` (YuNet + SFace MIT) and export `MiniFASNetV2.onnx` (Apache 2.0) + install `services/vision/requirements-cv.txt` to enable live neural inference.
2. **Real-world PAD/biometric evaluation**: Authorized bona fide and presentation-attack validation datasets are required to calibrate thresholds and measure real FAR/FRR/APCER/BPCER.
3. **Flutter SDK**: Not installed in this environment; `flutter analyze`, `flutter test`, and Android APK/AAB builds must be run where Flutter SDK is installed.
4. **iOS / TestFlight**: Requires macOS/Xcode (or hosted macOS CI runner) and Apple Developer signing credentials.
5. **Cloud Deployment & Paid Provisioning**: Dockerfiles, `docker-compose.yml`, RLS SQL, and CI workflows are ready; live deployment to Supabase/Cloud Run/Vercel awaits explicit user approval.
6. **Next.js / Recharts dependency notes**: `next` was upgraded from `15.1.3` to `15.5.12` to address the npm security advisory warning (CVE-2025-66478). `recharts@2.15.4` printed a deprecation notice recommending v3 in a future upgrade.
