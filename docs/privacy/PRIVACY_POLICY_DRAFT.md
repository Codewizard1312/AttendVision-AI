# Privacy Policy Draft & DPDP Act 2023 Obligations

> Draft for legal review — do **not** claim legal compliance without qualified counsel sign-off.

- **Data Collected**: Institutional identity, optional consent-gated encrypted facial embedding template (raw photos discarded immediately), foreground attendance-time GPS reading, device risk telemetry.
- **Purpose**: Strictly 1:1 student-initiated attendance verification. No mass surveillance or 1:N classroom scanning.
- **Rights**: Clear pre-enrollment notice, affirmative consent, withdrawal & template deletion (`DELETE /api/v1/biometrics/templates/me`), non-biometric attendance alternative without penalty, grievance redressal contact.
- **Safeguards**: Encryption at rest, TLS in transit, tenant isolation, retention auto-deletion jobs, minimal logging (no images, embeddings, tokens, or raw GPS in logs/notifications).
