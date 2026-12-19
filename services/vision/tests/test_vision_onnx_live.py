from __future__ import annotations

import sys
import time
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from fastapi.testclient import TestClient

VISION_DIR = Path(__file__).resolve().parents[1]
if str(VISION_DIR) not in sys.path:
    sys.path.insert(0, str(VISION_DIR))

from app.main import app
from app.liveness.passive import PassiveLivenessDetector
from app.pipeline.embeddings import OpenCVYuNetSFaceProvider

MODELS_DIR = VISION_DIR / "models"


def test_all_three_onnx_models_load_and_ready_reports_true():
    for fname in (
        "face_detection_yunet_2023mar.onnx",
        "face_recognition_sface_2021dec.onnx",
        "MiniFASNetV2.onnx",
        "MiniFASNetV2_APACHE2_LICENSE.txt",
    ):
        assert (MODELS_DIR / fname).exists(), f"Missing {fname}"

    client = TestClient(app)
    r = client.get("/ready")
    assert r.status_code == 200
    body = r.json()
    assert body["face_model_loaded"] is True
    assert body["passive_liveness_loaded"] is True
    assert body["active_model_version"] == "sface-v1-mit"


def test_yunet_sface_and_minifasnet_cpu_inference_smoke():
    provider = OpenCVYuNetSFaceProvider(models_dir=str(MODELS_DIR))
    passive = PassiveLivenessDetector(models_dir=str(MODELS_DIR))
    assert provider.weights_loaded is True
    assert passive.model_loaded is True

    # Blank synthetic frame (no real biometric data): verifies ONNX runtime executes cleanly
    # and YuNet correctly reports NO_FACE_DETECTED rather than hallucinating a face.
    img1 = Image.fromarray(np.full((320, 320, 3), 120, dtype=np.uint8), mode="RGB")
    img2 = Image.fromarray(np.full((320, 320, 3), 130, dtype=np.uint8), mode="RGB")

    t0 = time.perf_counter()
    count, emb, bbox, codes = provider.detect_and_embed_with_bbox(img1)
    det_ms = (time.perf_counter() - t0) * 1000.0
    assert count == 0
    assert emb is None
    assert bbox is None
    assert "NO_FACE_DETECTED" in codes

    t1 = time.perf_counter()
    liveness = passive.evaluate([img1, img2], face_bbox=None)
    pad_ms = (time.perf_counter() - t1) * 1000.0
    assert liveness.model_loaded is True
    assert 0.0 <= liveness.score <= 1.0
    assert liveness.model_version == "minifasnet-v2-apache2"
    print(f"CPU inference smoke: YuNet={det_ms:.1f}ms | MiniFASNetV2={pad_ms:.1f}ms | raw_score={liveness.score}")
