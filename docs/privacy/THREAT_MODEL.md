# Security Threat Model (STRIDE)

| Category | Threat | Mitigation | Residual Limitation |
|---|---|---|---|
| Spoofing (Face) | Printed photo, phone replay, recorded video | In-app capture, passive MiniFASNet, randomized active challenge, single-use nonce | High-end 3D masks / virtual cameras / deepfakes require manual review |
| Spoofing (GPS) | Mock location / fake GPS | Foreground freshness, accuracy checks, impossible travel check, mock flag risk score, QR/BLE pairing | OS-level spoofing cannot be guaranteed 100% detectable |
| Spoofing (QR) | Remote relay of classroom QR | Short rotating HMAC-SHA256 tokens (15-30s) bound to session + face + GPS | Real-time video relay remains theoretically possible |
| Tampering | Forged client verification scores | Zero client trust; server runs CV/GPS/QR and owns decision | Compromise of server keys requires rotation |
| Replay | Reused capture/request | Single-use DB nonce, TTL 90s, Idempotency-Key, UNIQUE(student_id, session_id) | None for exact replay |
| Disclosure | Cross-tenant or biometric leakage | Raw images discarded; Fernet/KMS encrypted templates; `institution_id` + RLS; log redaction | Key compromise requires incident response |
| Elevation | Horizontal/vertical privilege bypass | Server-side RBAC + class ownership + tenant checks | Covered by automated tests |
| DoS | 500 concurrent submissions / brute force | Rate limiting, async DB pooling, bounded CV workers, manual fallback | Small CPU instances may queue |
| Repudiation | Disputed manual override | Immutable `manual_overrides` + `audit_logs` with mandatory reason | Protect DB superuser access |
