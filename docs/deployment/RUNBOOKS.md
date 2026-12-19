# Operational Runbooks

1. **DB Outage**: Check `/api/v1/ready`, switch faculty to manual attendance fallback, verify pool/migrations before restoring traffic.
2. **Backend/Vision Outage**: Route unverified attempts to `pending_review` (never auto-approve), rollback Cloud Run revision if regression.
3. **High Failure Rate**: Group `verification_attempts` failure codes; adjust lighting/QR interval rather than blindly lowering thresholds.
4. **Model Rollback**: Pin previous container digest and flip active `model_versions` row; prompt re-enrollment if embedding version changed.
5. **Key Compromise**: Rotate `JWT_SECRET_KEY`, `QR_SIGNING_SECRET`, `VISION_INTERNAL_API_KEY`, or `BIOMETRIC_ENCRYPTION_KEY`; revoke sessions; log security incident.
6. **Biometric Exposure**: Isolate systems, preserve forensic logs, engage legal counsel for DPDP Act 2023 breach notification obligations.
7. **Backup Restore**: Restore to isolated staging DB, verify unique constraints & RLS before cutover.
8. **Incorrect Attendance**: Use audited `POST /api/v1/attendance/manual-override` with mandatory reason; never ad-hoc SQL updates.
