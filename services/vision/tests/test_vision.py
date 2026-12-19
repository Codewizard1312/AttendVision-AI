from __future__ import annotations

import base64
import io
import sys
from pathlib import Path
import numpy as np
from PIL import Image

VISION_DIR = str(Path(__file__).resolve().parents[1])
if VISION_DIR not in sys.path:
    sys.path.insert(0, VISION_DIR)

from app.liveness.active import ActiveChallengeObservation, generate_challenge_sequence, verify_active_challenge
from app.liveness.metrics import compute_evaluation_metrics
from app.liveness.passive import PassiveLivenessDetector
from app.pipeline.embeddings import cosine_similarity, get_model_registry
from app.pipeline.quality import assess_frame_quality


def _make_checkerboard(brightness: int = 128, contrast: int = 80, size: int = 240) -> Image.Image:
    arr = np.zeros((size, size, 3), dtype=np.uint8)
    for y in range(0, size, 8):
        for x in range(0, size, 8):
            val = brightness + (contrast // 2 if ((x // 8 + y // 8) % 2 == 0) else -contrast // 2)
            val = int(np.clip(val, 0, 255))
            arr[y:y+8, x:x+8] = val
    return Image.fromarray(arr, mode="RGB")


def test_frame_quality_passes_good_image():
    img = _make_checkerboard(130, 100, 240)
    res = assess_frame_quality(img)
    assert res.passed is True
    assert res.issues == []
    assert res.blur_score > 35.0


def test_frame_quality_rejects_low_light_and_blur():
    dark = Image.fromarray(np.full((240, 240, 3), 15, dtype=np.uint8))
    res = assess_frame_quality(dark)
    assert res.passed is False
    assert "LOW_LIGHT" in res.issues
    assert "BLURRY_IMAGE" in res.issues
    assert "LOW_CONTRAST" in res.issues


def test_frame_quality_rejects_low_resolution_and_overexposure():
    tiny = Image.fromarray(np.full((80, 80, 3), 245, dtype=np.uint8))
    res = assess_frame_quality(tiny)
    assert "LOW_RESOLUTION" in res.issues
    assert "OVEREXPOSED" in res.issues


def test_cosine_similarity_properties():
    assert abs(cosine_similarity([1, 0, 0], [1, 0, 0]) - 1.0) < 1e-5
    assert abs(cosine_similarity([1, 0, 0], [0, 1, 0]) - 0.0) < 1e-5
    assert abs(cosine_similarity([1, 0, 0], [-1, 0, 0]) + 1.0) < 1e-5


def test_active_challenge_generation_and_verification():
    steps = generate_challenge_sequence(accessible_alternative=False)
    assert len(steps) == 3
    assert steps[-1] == "neutral"

    acc_steps = generate_challenge_sequence(accessible_alternative=True)
    assert acc_steps == ["hold_neutral", "subtle_nod"]

    ok = verify_active_challenge(
        ["blink", "turn_left", "neutral"],
        [
            ActiveChallengeObservation(step="blink", ear_min=0.17, timestamp_ms=100),
            ActiveChallengeObservation(step="turn_left", yaw_degrees=-18.5, timestamp_ms=500),
            ActiveChallengeObservation(step="neutral", yaw_degrees=1.2, timestamp_ms=900),
        ],
    )
    assert ok.passed is True
    assert ok.missing_steps == []

    bad_order = verify_active_challenge(
        ["blink", "neutral"],
        [
            ActiveChallengeObservation(step="blink", ear_min=0.17, timestamp_ms=500),
            ActiveChallengeObservation(step="neutral", yaw_degrees=0.0, timestamp_ms=100),
        ],
    )
    assert bad_order.passed is False
    assert "CHALLENGE_OUT_OF_ORDER_TIMESTAMPS" in bad_order.reason_codes


def test_passive_liveness_reports_honest_unloaded_weights_and_static_frames():
    img = _make_checkerboard(130, 100, 160)
    det = PassiveLivenessDetector(models_dir="./nonexistent_models_dir")
    res = det.evaluate([img, img])
    assert res.model_loaded is False
    assert res.passed is False
    assert "PASSIVE_MODEL_WEIGHTS_NOT_INSTALLED" in res.flags
    assert "STATIC_FRAMES_SUSPECTED" in res.flags


def test_model_registry_flags_arcface_weights_non_commercial():
    reg = {m["name"]: m for m in get_model_registry()}
    assert reg["opencv_yunet_sface"]["commercial_use_allowed"] is True
    assert reg["minifasnet_v2"]["commercial_use_allowed"] is True
    assert reg["mediapipe_face_landmarker"]["commercial_use_allowed"] is True
    assert reg["arcface_adapter"]["commercial_use_allowed"] is False


def test_pad_evaluation_metrics():
    rep = compute_evaluation_metrics(
        genuine_scores=[0.82, 0.78, 0.50, 0.90],
        impostor_scores=[0.20, 0.35, 0.60, 0.10],
        bona_fide_liveness_scores=[0.90, 0.85, 0.55, 0.95],
        attack_liveness_scores=[0.12, 0.70, 0.25, 0.18],
        match_threshold=0.55,
        liveness_threshold=0.65,
        failed_acquisitions=1,
        total_attempts=10,
    )
    assert rep.far == 0.25
    assert rep.frr == 0.25
    assert rep.apcer == 0.25
    assert rep.bpcer == 0.25
    assert rep.acer == 0.25
    assert rep.ftar == 0.1
