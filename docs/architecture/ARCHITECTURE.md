# Software Architecture Document — AttendVision AI

## 1. System Context
```mermaid
flowchart LR
    Mobile["Flutter App (Android / iOS)"] -->|HTTPS + JWT| API["FastAPI Core API (services/api)"]
    Web["Next.js Portal (Faculty / HOD / Admin)"] -->|HTTPS + JWT| API
    API -->|Internal Key + TLS| Vision["Vision Service (services/vision)"]
    API -->|SQLAlchemy Async| DB[("PostgreSQL + pgvector")]
    API -->|Nonces / Rate Limits| Redis[("Redis")]
    API --> Worker["Background Worker (services/workers)"]
    Worker --> DB
    Worker --> Push["FCM / APNs"]
```

## 2. Verified Model Licensing (Code AND Pretrained Weights)
| Component | Model | Code License | Weights License | Commercial Use | Decision |
|---|---|---|---|---|---|
| Face Detector | OpenCV YuNet (`opencv_zoo`) | MIT | MIT | Allowed | **Default detector** |
| Face Embedding | OpenCV SFace (`opencv_zoo`, 128-d) | Apache 2.0 / MIT | MIT | Allowed | **Default embedding model** |
| ArcFace Adapter | InsightFace zoo (`buffalo_l`, `antelopev2`, 512-d) | MIT | **Non-Commercial Research Only** | **Prohibited without paid license / custom training** | **Interface adapter only (`ArcFaceAdapter`)** |
| Landmarks / Pose | MediaPipe Face Landmarker | Apache 2.0 | Apache 2.0 | Allowed (no ID/surveillance) | **Active liveness geometry only** |
| Passive Anti-Spoof | Silent-Face-Anti-Spoofing (`MiniFASNetV2`) | Apache 2.0 | Apache 2.0 (Minivision) | Allowed w/ NOTICE attribution | **Default passive liveness adapter** |

> Verify exact upstream license/NOTICE files before commercial redistribution. This is engineering documentation, not legal advice.

## 3. Core Architectural Rules
- Zero client trust: backend validates sessions, challenges, GPS, QR HMAC, vision results, uniqueness, and records final attendance.
- Tenant isolation: `institution_id` on every tenant-scoped entity + API query scoping + PostgreSQL RLS (`database/policies/rls.sql`).
- Lightweight dev mode (`LIGHTWEIGHT_MODE=true`): supports SQLite async for zero-Docker local runs on 8 GB RAM laptops; staging/production strictly use PostgreSQL + pgvector.
- Graceful degradation: when vision or network fails, faculty switches to audited manual attendance rather than auto-approving unverified attempts.
