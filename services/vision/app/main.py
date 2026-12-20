from __future__ import annotations

import hmac
from functools import lru_cache
import time
import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.config import get_vision_settings
from app.liveness.active import ActiveChallengeObservation, verify_active_challenge
from app.liveness.metrics import compute_evaluation_metrics
from app.liveness.passive import PassiveLivenessDetector
from app.pipeline.embeddings import (
    OpenCVYuNetSFaceProvider,
    cosine_similarity,
    get_model_registry,
    l2_normalize,
)
from app.pipeline.quality import assess_frame_quality, decode_image_base64

app = FastAPI(title="AttendVision AI — Vision Service", version="0.1.0")


def _require_internal_key(x_internal_api_key: str | None = Header(default=None)) -> None:
    settings = get_vision_settings()
    if not settings.vision_internal_api_key:
        if settings.app_env.lower() == "production":
            raise HTTPException(
                status_code=503,
                detail="Vision service misconfigured: VISION_INTERNAL_API_KEY is required in production.",
            )
        return
    if not x_internal_api_key or not hmac.compare_digest(
        x_internal_api_key, settings.vision_internal_api_key
    ):
        raise HTTPException(status_code=401, detail="Invalid internal API key")


@lru_cache(maxsize=1)
def _get_provider() -> OpenCVYuNetSFaceProvider:
    settings = get_vision_settings()
    return OpenCVYuNetSFaceProvider(models_dir=settings.vision_models_dir)


@lru_cache(maxsize=1)
def _get_passive_detector() -> PassiveLivenessDetector:
    settings = get_vision_settings()
    return PassiveLivenessDetector(
        models_dir=settings.vision_models_dir,
        threshold=settings.vision_passive_liveness_threshold,
    )


class ObservationSchema(BaseModel):
    step: str
    ear_min: float | None = None
    yaw_degrees: float | None = None
    pitch_degrees: float | None = None
    timestamp_ms: int | None = None


class EnrollRequest(BaseModel):
    frames_base64: list[str] = Field(min_length=1, max_length=10)


class VerifyRequest(BaseModel):
    frames_base64: list[str] = Field(min_length=1, max_length=10)
    expected_embedding: list[float]
    expected_challenge_steps: list[str] = Field(default_factory=list)
    challenge_observations: list[ObservationSchema] = Field(default_factory=list)
    match_threshold: float | None = None


class PadEvalRequest(BaseModel):
    genuine_scores: list[float] = Field(default_factory=list)
    impostor_scores: list[float] = Field(default_factory=list)
    bona_fide_liveness_scores: list[float] = Field(default_factory=list)
    attack_liveness_scores: list[float] = Field(default_factory=list)
    match_threshold: float = 0.55
    liveness_threshold: float = 0.65
    failed_acquisitions: int = 0
    total_attempts: int = 0


@app.get("/health")
async def health():
    return {"status": "ok", "service": "attendvision-vision", "version": "0.1.0"}


@app.get("/ready")
async def ready():
    provider = _get_provider()
    passive = _get_passive_detector()
    return {
        "status": "ready",
        "face_model_loaded": provider.weights_loaded,
        "passive_liveness_loaded": passive.model_loaded,
        "active_model_version": provider.version,
        "note": (
            "All ONNX weights loaded."
            if (provider.weights_loaded and passive.model_loaded)
            else "Running without downloaded ONNX weights; inference endpoints report explicit WEIGHTS_NOT_INSTALLED codes."
        ),
    }


@app.get("/models")
async def list_models():
    return {"models": get_model_registry()}


@app.post("/internal/v1/enroll", dependencies=[Depends(_require_internal_key)])
async def enroll(payload: EnrollRequest):
    t0 = time.perf_counter()
    settings = get_vision_settings()
    provider = _get_provider()
    quality_reports = []
    embeddings = []
    issues: list[str] = []

    for b64 in payload.frames_base64:
        try:
            img = decode_image_base64(b64)
        except Exception:
            issues.append("INVALID_IMAGE_ENCODING")
            continue
        q = assess_frame_quality(
            img,
            min_blur_score=settings.vision_min_blur_score,
            min_brightness=settings.vision_min_brightness,
            max_brightness=settings.vision_max_brightness,
        )
        quality_reports.append({
            "passed": q.passed,
            "width": q.width,
            "height": q.height,
            "brightness": q.brightness,
            "contrast": q.contrast,
            "blur_score": q.blur_score,
            "issues": q.issues,
            "feedback": q.feedback,
        })
        if not q.passed:
            issues.extend(q.issues)
            continue
        face_count, emb, model_codes = provider.detect_and_embed(img)
        if emb is None:
            issues.extend(model_codes)
        elif face_count == 1:
            embeddings.append(emb)

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if not embeddings:
        return {
            "accepted": False,
            "model_version": provider.version,
            "embedding": None,
            "embedding_dim": provider.embedding_dim,
            "sample_count": 0,
            "quality_reports": quality_reports,
            "issues": sorted(set(issues)),
            "latency_ms": latency_ms,
        }

    mean_emb = l2_normalize(np.mean(np.asarray(embeddings, dtype=np.float32), axis=0)).tolist()
    return {
        "accepted": True,
        "model_version": provider.version,
        "embedding": mean_emb,
        "embedding_dim": len(mean_emb),
        "sample_count": len(embeddings),
        "quality_reports": quality_reports,
        "issues": sorted(set(issues)),
        "latency_ms": latency_ms,
    }


@app.post("/internal/v1/verify", dependencies=[Depends(_require_internal_key)])
async def verify(payload: VerifyRequest):
    t0 = time.perf_counter()
    settings = get_vision_settings()
    provider = _get_provider()
    passive_detector = _get_passive_detector()
    threshold = payload.match_threshold if payload.match_threshold is not None else settings.vision_match_threshold

    images = []
    reason_codes: list[str] = []
    for b64 in payload.frames_base64:
        try:
            images.append(decode_image_base64(b64))
        except Exception:
            reason_codes.append("INVALID_IMAGE_ENCODING")

    if not images:
        return {
            "identity_passed": False,
            "passive_liveness_passed": False,
            "active_liveness_passed": False,
            "face_match_score": 0.0,
            "passive_liveness_score": 0.0,
            "model_version": provider.version,
            "reason_codes": sorted(set(reason_codes or ["NO_VALID_FRAMES"])),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    q = assess_frame_quality(
        images[0],
        min_blur_score=settings.vision_min_blur_score,
        min_brightness=settings.vision_min_brightness,
        max_brightness=settings.vision_max_brightness,
    )
    if not q.passed:
        reason_codes.extend(q.issues)

    face_count, live_emb, face_bbox, model_codes = provider.detect_and_embed_with_bbox(images[0])
    reason_codes.extend(model_codes)

    passive = passive_detector.evaluate(images, face_bbox=face_bbox)
    if not passive.passed:
        reason_codes.extend(passive.flags)

    active = verify_active_challenge(
        payload.expected_challenge_steps,
        [ActiveChallengeObservation(**o.model_dump()) for o in payload.challenge_observations],
    )
    if not active.passed:
        reason_codes.extend(active.reason_codes)
    match_score = 0.0
    identity_passed = False
    if live_emb is not None and face_count == 1:
        match_score = cosine_similarity(live_emb, payload.expected_embedding)
        identity_passed = match_score >= threshold
        if not identity_passed:
            reason_codes.append("IDENTITY_MISMATCH")

    return {
        "identity_passed": identity_passed,
        "passive_liveness_passed": passive.passed,
        "passive_model_loaded": passive.model_loaded,
        "active_liveness_passed": active.passed,
        "face_match_score": round(match_score, 4),
        "passive_liveness_score": passive.score,
        "face_model_loaded": provider.weights_loaded,
        "quality": {
            "passed": q.passed,
            "brightness": q.brightness,
            "contrast": q.contrast,
            "blur_score": q.blur_score,
            "feedback": q.feedback,
        },
        "active_details": {
            "completed_steps": active.completed_steps,
            "missing_steps": active.missing_steps,
        },
        "model_version": provider.version,
        "reason_codes": sorted(set(reason_codes)),
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


@app.post("/internal/v1/evaluate-pad", dependencies=[Depends(_require_internal_key)])
async def evaluate_pad(payload: PadEvalRequest):
    report = compute_evaluation_metrics(
        genuine_scores=payload.genuine_scores,
        impostor_scores=payload.impostor_scores,
        bona_fide_liveness_scores=payload.bona_fide_liveness_scores,
        attack_liveness_scores=payload.attack_liveness_scores,
        match_threshold=payload.match_threshold,
        liveness_threshold=payload.liveness_threshold,
        failed_acquisitions=payload.failed_acquisitions,
        total_attempts=payload.total_attempts,
    )
    return report.__dict__
