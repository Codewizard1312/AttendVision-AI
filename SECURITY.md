# Security Policy

## Reporting a Vulnerability
Do **not** open public issues for security vulnerabilities. Report privately to `security@attendvision.example` (replace with your institution's real security contact before public release) using **synthetic** data only.

## Core Security Controls
- Strict server-side RBAC and multi-tenant isolation (`institution_id` + PostgreSQL RLS).
- Consent-gated biometric enrollment; raw facial images discarded immediately after processing.
- Envelope-encrypted, versioned numeric templates (`BIOMETRIC_ENCRYPTION_KEY` / cloud KMS).
- Single-use random challenges, short TTL, idempotency keys, and DB uniqueness `(student_id, attendance_session_id)`.
- Non-biometric attendance alternative supported without penalty.

## Known Limitations
- Deepfakes, camera injection, and 3D masks can bypass software-only liveness detectors; high-risk attempts route to manual review.
- QR codes can be relayed and BLE beacons can be manipulated.
- GPS mock-location detection is heuristic and cannot guarantee 100% detection.
- Play Integrity / App Attest are risk signals, not infallible proof.
