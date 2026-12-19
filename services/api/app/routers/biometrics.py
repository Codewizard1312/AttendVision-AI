from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import encrypt_biometric_embedding
from app.models.identity import (
    BiometricEnrollment, BiometricTemplate, PrivacyAuthorization, Student,
)
from app.models.platform import DataDeletionRequest, ModelVersion
from app.services.audit import log_audit
from app.services.deps import CurrentUserContext, require_roles

router = APIRouter(prefix="/biometrics", tags=["biometrics"])


class PrivacyConsentRequest(BaseModel):
    consent_given: bool
    alternative_requested: bool = False
    policy_version: str = "1.0"
    notice_text: str | None = None
    notes: str | None = None


class EnrollmentCompleteRequest(BaseModel):
    enrollment_id: uuid.UUID
    frames_base64: list[str] = Field(min_length=1, max_length=10)


@router.post("/privacy-consent")
async def record_privacy_consent(
    payload: PrivacyConsentRequest,
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    notice_hash = hashlib.sha256((payload.notice_text or "default-notice-v1").encode("utf-8")).hexdigest()
    auth = PrivacyAuthorization(
        institution_id=student.institution_id,
        user_id=ctx.user.id,
        student_id=student.id,
        consent_given=payload.consent_given,
        alternative_requested=payload.alternative_requested,
        policy_version=payload.policy_version,
        notice_text_hash=notice_hash,
        notes=payload.notes,
    )
    db.add(auth)
    if payload.alternative_requested:
        student.non_biometric_approved = True
    await log_audit(
        db,
        action="PRIVACY_CONSENT_RECORDED",
        entity_type="privacy_authorization",
        actor_user_id=ctx.user.id,
        institution_id=student.institution_id,
        details={"consent_given": payload.consent_given, "alternative_requested": payload.alternative_requested},
    )
    await db.commit()
    return {
        "id": str(auth.id),
        "consent_given": auth.consent_given,
        "alternative_requested": auth.alternative_requested,
        "non_biometric_approved": student.non_biometric_approved,
    }


@router.post("/enrollment/start")
async def start_enrollment(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    consent = (
        await db.execute(
            select(PrivacyAuthorization)
            .where(
                PrivacyAuthorization.student_id == student.id,
                PrivacyAuthorization.consent_given.is_(True),
                PrivacyAuthorization.revoked_at.is_(None),
            )
            .order_by(PrivacyAuthorization.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if consent is None:
        raise HTTPException(
            status_code=403,
            detail="Affirmative biometric privacy consent is required before enrollment.",
        )

    enrollment = BiometricEnrollment(
        institution_id=student.institution_id,
        student_id=student.id,
        status="started",
    )
    db.add(enrollment)
    await db.commit()
    await db.refresh(enrollment)
    return {
        "enrollment_id": str(enrollment.id),
        "status": enrollment.status,
        "instructions": [
            "Ensure bright, even lighting on your face.",
            "Keep only your face inside the oval guide.",
            "Capture 3-5 live frames with slight neutral/left/right pose variation.",
            "Raw images are discarded immediately after template generation.",
        ],
    }


@router.post("/enrollment/complete")
async def complete_enrollment(
    payload: EnrollmentCompleteRequest,
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    enrollment = await db.get(BiometricEnrollment, payload.enrollment_id)
    if enrollment is None or enrollment.student_id != student.id:
        raise HTTPException(status_code=404, detail="Enrollment session not found")
    if enrollment.status != "started":
        raise HTTPException(status_code=409, detail=f"Enrollment already in status={enrollment.status}")

    try:
        async with httpx.AsyncClient(timeout=settings.vision_timeout_seconds) as client:
            resp = await client.post(
                f"{settings.vision_service_url}/internal/v1/enroll",
                headers={"X-Internal-API-Key": settings.vision_internal_api_key},
                json={"frames_base64": payload.frames_base64},
            )
            vision_data = resp.json()
    except Exception:
        enrollment.status = "rejected"
        enrollment.failure_reason = "VISION_SERVICE_UNAVAILABLE"
        await db.commit()
        raise HTTPException(status_code=503, detail="Vision verification service unavailable")

    if not vision_data.get("accepted") or not vision_data.get("embedding"):
        enrollment.status = "rejected"
        enrollment.failure_reason = ",".join(vision_data.get("issues", ["ENROLLMENT_REJECTED"]))[:250]
        enrollment.quality_summary = {"issues": vision_data.get("issues", [])}
        await db.commit()
        return {
            "accepted": False,
            "enrollment_id": str(enrollment.id),
            "issues": vision_data.get("issues", []),
            "quality_reports": vision_data.get("quality_reports", []),
        }

    model_ver_str = vision_data.get("model_version", "sface-v1-mit")
    mv = (await db.execute(select(ModelVersion).where(ModelVersion.version == model_ver_str))).scalar_one_or_none()
    if mv is None:
        mv = ModelVersion(
            name="opencv_yunet_sface",
            version=model_ver_str,
            task_type="detection+embedding",
            embedding_dim=len(vision_data["embedding"]),
            license_name="MIT (opencv_zoo)",
            commercial_use_allowed=True,
            calibrated_threshold=settings.vision_match_threshold,
            is_active=True,
        )
        db.add(mv)
        await db.flush()

    # Revoke prior active templates for this student
    old_templates = (
        await db.execute(
            select(BiometricTemplate).where(
                BiometricTemplate.student_id == student.id,
                BiometricTemplate.is_active.is_(True),
            )
        )
    ).scalars().all()
    next_version = 1
    now = datetime.now(timezone.utc)
    for t in old_templates:
        t.is_active = False
        t.revoked_at = now
        next_version = max(next_version, t.template_version + 1)

    encrypted = encrypt_biometric_embedding(vision_data["embedding"])
    template = BiometricTemplate(
        institution_id=student.institution_id,
        student_id=student.id,
        enrollment_id=enrollment.id,
        model_version_id=mv.id,
        encrypted_embedding=encrypted,
        embedding_dim=len(vision_data["embedding"]),
        template_version=next_version,
        is_active=True,
    )
    db.add(template)

    enrollment.status = "completed"
    enrollment.sample_count = int(vision_data.get("sample_count", 1))
    enrollment.quality_summary = {"issues": vision_data.get("issues", []), "latency_ms": vision_data.get("latency_ms")}
    enrollment.completed_at = now

    await log_audit(
        db,
        action="BIOMETRIC_ENROLLMENT_COMPLETED",
        entity_type="biometric_template",
        actor_user_id=ctx.user.id,
        institution_id=student.institution_id,
        details={"model_version": model_ver_str, "template_version": next_version, "sample_count": enrollment.sample_count},
    )
    await db.commit()
    return {
        "accepted": True,
        "enrollment_id": str(enrollment.id),
        "template_version": next_version,
        "model_version": model_ver_str,
        "sample_count": enrollment.sample_count,
    }


@router.get("/enrollment/status")
async def enrollment_status(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    active_tpl = (
        await db.execute(
            select(BiometricTemplate)
            .where(BiometricTemplate.student_id == student.id, BiometricTemplate.is_active.is_(True))
            .order_by(BiometricTemplate.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    consent = (
        await db.execute(
            select(PrivacyAuthorization)
            .where(PrivacyAuthorization.student_id == student.id, PrivacyAuthorization.revoked_at.is_(None))
            .order_by(PrivacyAuthorization.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    return {
        "enrolled": active_tpl is not None,
        "template_version": active_tpl.template_version if active_tpl else None,
        "embedding_dim": active_tpl.embedding_dim if active_tpl else None,
        "consent_given": bool(consent and consent.consent_given),
        "non_biometric_approved": student.non_biometric_approved,
    }


@router.post("/re-enrollment")
async def request_re_enrollment(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    now = datetime.now(timezone.utc)
    old_templates = (
        await db.execute(
            select(BiometricTemplate).where(BiometricTemplate.student_id == student.id, BiometricTemplate.is_active.is_(True))
        )
    ).scalars().all()
    for t in old_templates:
        t.is_active = False
        t.revoked_at = now

    enrollment = BiometricEnrollment(
        institution_id=student.institution_id,
        student_id=student.id,
        status="started",
    )
    db.add(enrollment)
    await log_audit(
        db,
        action="BIOMETRIC_RE_ENROLLMENT_STARTED",
        entity_type="biometric_enrollment",
        actor_user_id=ctx.user.id,
        institution_id=student.institution_id,
    )
    await db.commit()
    await db.refresh(enrollment)
    return {"enrollment_id": str(enrollment.id), "status": "started", "previous_templates_revoked": len(old_templates)}


@router.delete("/templates/me")
async def delete_my_templates(
    ctx: CurrentUserContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="Student profile not found")

    templates = (
        await db.execute(select(BiometricTemplate).where(BiometricTemplate.student_id == student.id))
    ).scalars().all()
    count = len(templates)
    for t in templates:
        await db.delete(t)

    now = datetime.now(timezone.utc)
    consents = (
        await db.execute(
            select(PrivacyAuthorization).where(
                PrivacyAuthorization.student_id == student.id,
                PrivacyAuthorization.revoked_at.is_(None),
            )
        )
    ).scalars().all()
    for c in consents:
        c.revoked_at = now

    student.non_biometric_approved = True
    req = DataDeletionRequest(
        institution_id=student.institution_id,
        user_id=ctx.user.id,
        scope="biometric_templates",
        reason="Student self-service deletion request",
        status="completed",
        processed_by_id=ctx.user.id,
        processed_at=now,
    )
    db.add(req)
    await log_audit(
        db,
        action="BIOMETRIC_TEMPLATES_DELETED",
        entity_type="student",
        actor_user_id=ctx.user.id,
        institution_id=student.institution_id,
        entity_id=str(student.id),
        details={"deleted_count": count},
    )
    await db.commit()
    return {"deleted_templates": count, "non_biometric_approved": True, "deletion_request_id": str(req.id)}
