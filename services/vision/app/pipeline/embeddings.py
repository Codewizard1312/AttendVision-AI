from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
import numpy as np
from PIL import Image


def l2_normalize(vec: list[float] | np.ndarray) -> np.ndarray:
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm == 0.0:
        return arr
    return arr / norm


def cosine_similarity(a: list[float] | np.ndarray, b: list[float] | np.ndarray) -> float:
    va = l2_normalize(a)
    vb = l2_normalize(b)
    if va.shape != vb.shape or va.size == 0:
        raise ValueError(f"Embedding dimension mismatch: {va.shape} vs {vb.shape}")
    return float(np.clip(np.dot(va, vb), -1.0, 1.0))


class FaceModelProvider(ABC):
    name: str
    version: str
    embedding_dim: int
    license_name: str
    commercial_use_allowed: bool
    weights_loaded: bool

    @abstractmethod
    def detect_and_embed(self, image: Image.Image) -> tuple[int, list[float] | None, list[str]]:
        """Returns (face_count, normalized_embedding_or_none, feedback_codes)."""


class OpenCVYuNetSFaceProvider(FaceModelProvider):
    """Commercially permissible default provider using OpenCV Zoo YuNet + SFace (MIT)."""

    name = "opencv_yunet_sface"
    version = "sface-v1-mit"
    embedding_dim = 128
    license_name = "MIT (opencv_zoo)"
    commercial_use_allowed = True

    def __init__(self, models_dir: str = "./models") -> None:
        self.models_dir = Path(models_dir)
        self.yunet_path = self.models_dir / "face_detection_yunet_2023mar.onnx"
        self.sface_path = self.models_dir / "face_recognition_sface_2021dec.onnx"
        self.weights_loaded = False
        self._detector = None
        self._recognizer = None
        self._try_load()

    def _try_load(self) -> None:
        if not (self.yunet_path.exists() and self.sface_path.exists()):
            return
        try:
            import cv2  # type: ignore
            self._detector = cv2.FaceDetectorYN.create(
                str(self.yunet_path), "", (320, 320), 0.7, 0.3, 5000
            )
            self._recognizer = cv2.FaceRecognizerSF.create(str(self.sface_path), "")
            self.weights_loaded = True
        except Exception:
            self.weights_loaded = False

    def detect_and_embed_with_bbox(
        self, image: Image.Image
    ) -> tuple[int, list[float] | None, tuple[int, int, int, int] | None, list[str]]:
        """Returns (face_count, embedding, (x, y, w, h) bbox, feedback_codes)."""
        if not self.weights_loaded:
            return 0, None, None, ["MODEL_WEIGHTS_NOT_INSTALLED"]
        import cv2  # type: ignore
        bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
        h, w = bgr.shape[:2]
        self._detector.setInputSize((w, h))
        _, faces = self._detector.detect(bgr)
        if faces is None or len(faces) == 0:
            return 0, None, None, ["NO_FACE_DETECTED"]
        if len(faces) > 1:
            return len(faces), None, None, ["MULTIPLE_FACES_DETECTED"]
        face = faces[0]
        bx, by, bw, bh = int(face[0]), int(face[1]), int(face[2]), int(face[3])
        aligned = self._recognizer.alignCrop(bgr, face)
        feat = self._recognizer.feature(aligned).flatten()
        return 1, l2_normalize(feat).tolist(), (bx, by, bw, bh), []

    def detect_and_embed(self, image: Image.Image) -> tuple[int, list[float] | None, list[str]]:
        count, emb, _bbox, codes = self.detect_and_embed_with_bbox(image)
        return count, emb, codes


class ArcFaceAdapter(FaceModelProvider):
    """
    ArcFace-compatible 512-d interface.
    IMPORTANT: InsightFace default pretrained weights (buffalo_l, antelopev2) are
    NON-COMMERCIAL research-only. Supply independently trained or licensed weights.
    """

    name = "arcface_adapter"
    version = "arcface-512-unlicensed-placeholder"
    embedding_dim = 512
    license_name = "Requires custom commercial license / self-trained weights"
    commercial_use_allowed = False
    weights_loaded = False

    def detect_and_embed(self, image: Image.Image) -> tuple[int, list[float] | None, list[str]]:
        return 0, None, ["ARCFACE_COMMERCIAL_WEIGHTS_REQUIRED"]


def get_model_registry() -> list[dict]:
    return [
        {
            "name": "opencv_yunet_sface",
            "version": "sface-v1-mit",
            "task_type": "detection+embedding",
            "embedding_dim": 128,
            "license_name": "MIT (opencv_zoo)",
            "commercial_use_allowed": True,
            "calibrated_threshold": 0.55,
            "notes": "Default commercially safe CPU-friendly pipeline.",
        },
        {
            "name": "arcface_adapter",
            "version": "arcface-512-adapter",
            "task_type": "embedding",
            "embedding_dim": 512,
            "license_name": "Code MIT; InsightFace pretrained weights NON-COMMERCIAL",
            "commercial_use_allowed": False,
            "calibrated_threshold": None,
            "notes": "Activate only with licensed or self-trained commercial weights.",
        },
        {
            "name": "minifasnet_v2",
            "version": "minifasnet-v2-apache2",
            "task_type": "passive_liveness",
            "embedding_dim": None,
            "license_name": "Apache 2.0 (Minivision Silent-Face-Anti-Spoofing)",
            "commercial_use_allowed": True,
            "calibrated_threshold": 0.65,
            "notes": "Requires copyright/NOTICE attribution. Input: 80x80 BGR float32 [0,255], 2.7x bbox crop; class index 1 = live.",
        },
        {
            "name": "mediapipe_face_landmarker",
            "version": "mp-face-landmarker-apache2",
            "task_type": "landmarks_active_liveness",
            "embedding_dim": None,
            "license_name": "Apache 2.0 (Google AI Edge)",
            "commercial_use_allowed": True,
            "calibrated_threshold": None,
            "notes": "Spatial geometry/blink/pose only; never used for identification or surveillance.",
        },
    ]
