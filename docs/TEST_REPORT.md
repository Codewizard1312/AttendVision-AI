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

## 4. Live ONNX Neural Inference Verification (Added 2026-12-19)

| Check | Result |
|---|---|
| `opencv-python-headless==5.1.0.95` & `onnxruntime==1.32.0` | Installed in `.venv` (Python 3.14.10) |
| `face_detection_yunet_2023mar.onnx` (MIT, opencv_zoo) | Downloaded (`232,589` bytes) |
| `face_recognition_sface_2021dec.onnx` (MIT, opencv_zoo) | Downloaded (`38,696,353` bytes) |
| `MiniFASNetV2.onnx` (Apache 2.0, Minivision) | Downloaded (`1,744,116` bytes, SHA-256 `d7b3cd9ba8a7ceb13baa8c4720902e27ca3112eff52f926c08804af6b6eecc7b` verified) |
| `MiniFASNetV2_APACHE2_LICENSE.txt` | Retained for Apache 2.0 attribution |
| `services/vision/tests` (incl. `test_vision_onnx_live.py`) | **10 passed, 0 failed** (2.91s) |
| CPU smoke latency (320×320 blank synthetic frames) | **YuNet: 33.2 ms** (`NO_FACE_DETECTED`), **MiniFASNetV2 (2 frames): 20.3 ms** (`raw_score=0.2823`, rejected below `0.65`) |
| Upstream preprocessing audit | Verified against `minivision-ai/Silent-Face-Anti-Spoofing`: 2.7× bbox crop, **BGR float32 `[0, 255]`** (no `/255`), softmax index `1` = Real/Live |

## 5. Live Full-Stack Integration & Admin CRUD Verification (Added 2026-12-19)

| Check | Result |
|---|---|
| `apps/web` TypeScript (`tsc --noEmit`) & `next build` | **Passed (9/9 static routes incl. `/admin/manage`)** |
| Live HTTP Vision `:18001/ready` | `face_model_loaded: true`, `passive_liveness_loaded: true`, `sface-v1-mit` |
| Live HTTP API `:18000/api/v1/ready` | `database: "connected"`, `vision_service: "ready"`, `vision_details` populated |
| Live HTTP Web `:13000` routes | `/login`, `/faculty`, `/admin`, `/admin/manage`, `/student` all **HTTP 200** |
| Live API -> Vision enrollment roundtrip | High-contrast synthetic PNG passed quality (`blur_score=10244.3`) and live YuNet returned `accepted: false, issues: ["NO_FACE_DETECTED"]` |
| Bug caught & fixed | Changed seeded demo emails from reserved `.local` TLD to `.edu` (`@demo.attendvision.edu`) so `email-validator 2.4.0` accepts login |
| PAD evaluation harness (`tests/anti-spoofing/evaluate_pad.py --self-test`) | **Passed** (3 synthetic blank frames, live YuNet + MiniFASNetV2, `mean_latency_ms: 51.44`) |
| API pytest suite (`services/api/tests`) | **5 passed, 0 failed** (11.95s) |

## 6. Alembic Migration, Security & Concurrency Verification (Added 2026-12-19)

| Check | Result |
|---|---|
| `alembic.ini` fix + autogenerated migration `43dd8e002734_initial_schema_45_tables.py` | **Passed** (`alembic upgrade head` succeeded on fresh DB) |
| `services/api/tests/test_security_and_concurrency.py` | **Passed** (unassigned faculty 403, expired challenge 400, outside campus + mock GPS + expired QR rejected, replay 409, concurrent `asyncio.gather` -> `[200, 409]` with exactly 1 DB row) |
| `services/api/tests` (full suite) | **6 passed, 0 failed** (13.99s) |
| `services/vision/tests` (full suite incl. live ONNX) | **10 passed, 0 failed** (4.23s) |
| `apps/web` (`tsc --noEmit` + `next build`) | **Passed (10/10 static routes, incl. faculty correction review & student timetable/leave panels)** |

## 7. Flutter 3.32.8 Verification & DB+ONNX Benchmarks (Added 2026-12-20)

| Check | Result |
|---|---|
| `flutter pub get` (`apps/mobile`, Flutter 3.32.8 / Dart 3.8.1) | **Passed** (101 packages resolved) |
| `flutter analyze` | **No issues found!** (fixed `DropdownButtonFormField` `initialValue` -> `value` & wired `Idempotency-Key` header in `verify_attendance_screen.dart`) |
| `flutter test` (`widget_test.dart`) | **All tests passed!** |
| Core API + SQLite DB (`GET /students/me/analytics`, 500 reqs, c=50) | **43.9 req/s**, p50=`1079.8ms`, p95=`1791.1ms`, p99=`2235.5ms`, max=`3363.4ms`, **0 errors (0.00%)** |
| Vision ONNX CPU (`quality+YuNet+MiniFASNetV2`, 320×320, n=30 sequential) | **20.7 req/s**, p50=`32.8ms`, p95=`52.8ms`, p99=`70.7ms`, mean=`48.2ms`, **0 errors (0.00%)** |
| Android Studio / Android SDK | Not installed yet (required for `flutter build apk`/`aab`) |
| GitHub CLI (`gh`) | Installed, **not logged in** (`gh auth login` required before remote push) |

## 8. Live Cloud E2E, Supabase Security, CI & Android APK Verification (2026-12-20)

| Check | Result |
|---|---|
| Supabase PostgreSQL (`zqvjscyoucueetlnxgvl`, `ap-south-1`) | **46/46 tables**, **RLS enabled on 46/46**, **38** tenant-isolation policies, `alembic_version = 43dd8e002734`, **0 WARN/ERROR** Security Advisor lints (only 8 intentional deny-all `INFO` tables) |
| Live Cloud E2E Suite (Vercel + Render API + Render Vision + Supabase) | **39 passed, 0 failed** (after adding `CORS_ORIGINS` and `VISION_SERVICE_URL` on Render `attendvision-api`) |
| Live Cloud E2E — **Passed (36)** | All 7 Vercel routes HTTP 200; baked `NEXT_PUBLIC_API_URL=https://attendvision-api.onrender.com/api/v1`; `API /health` 200; `VISION /ready` 200 (`face_model_loaded: true`, `passive_liveness_loaded: true`, `sface-v1-mit`); Vision unauthenticated call rejected (`401`); `API /ready` DB connected; CORS blocks `https://evil.example`; all 5 synthetic logins (`admin`, `hod`, `faculty`, `student`, `student2`) 200; RBAC blocks student from admin/faculty endpoints (`403`); Admin/HOD/Student dashboards & CRUD reads 200; rotating QR 200; challenge issuance 200; geofence inside (`7.4m`, pass), outside (`13057.58m`, fail), mock GPS (fail); CSV/XLSX/PDF exports 200 |
| Live Cloud E2E — **Previously Failed, Now PASSED (3/3)** | (1) `CORS OPTIONS Vercel`: `200`, `ACAO: https://attend-vision-ai-five.vercel.app` (`https://evil.example` still blocked `400`). (2) `API /ready`: `200`, `database: "connected"`, `vision_service: "ready"` (`face_model_loaded: true`, `passive_liveness_loaded: true`, `sface-v1-mit`). (3) `API -> VISION live ONNX enrollment roundtrip` (synthetic 320x320 checkerboard PNG): `200`, quality passed (`brightness=130.0`, `contrast=90.0`, `blur_score=6689.93`), YuNet returned `accepted: false, issues: ["NO_FACE_DETECTED"]` |
| GitHub Actions CI (`ci.yml`, run `50651792594` on `d3c8a4b`) | **4/4 jobs passed** (`secret-scan`, `backend-and-vision-tests`, `web-build`, `flutter-check`) |
| Android Release APK (`android-apk.yml`, run `50651797605` on `d3c8a4b`) | **Passed in 12m11s** — artifact `attendvision-android-apk` (`34,878,663` bytes / ~33.3 MB, expires `2027-01-03T16:53:16Z`), built with `API_BASE_URL=https://attendvision-api.onrender.com/api/v1`, `compileSdk 36`, `minSdk 23`, `NDK 27.0.12077973` |
