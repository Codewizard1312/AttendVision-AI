from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import numpy as np
from PIL import Image


@dataclass
class PassiveLivenessResult:
    score: float
    passed: bool
    model_loaded: bool
    model_version: str
    signals: dict[str, float] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)


def _crop_with_scale(
    rgb: np.ndarray,
    bbox: tuple[int, int, int, int] | None,
    scale: float = 2.7,
    out_size: int = 80,
) -> np.ndarray:
    """
    Matches Minivision Silent-Face-Anti-Spoofing CropImage (2.7x margin around face bbox)
    and converts RGB -> BGR, float32 in [0.0, 255.0] per upstream src/data_io/functional.py.
    """
    src_h, src_w = rgb.shape[:2]
    if bbox is not None:
        x, y, box_w, box_h = bbox
        scale = min((src_h - 1) / max(1, box_h), min((src_w - 1) / max(1, box_w), scale))
        new_width = box_w * scale
        new_height = box_h * scale
        center_x = box_w / 2.0 + x
        center_y = box_h / 2.0 + y
        left_top_x = max(0, int(center_x - new_width / 2.0))
        left_top_y = max(0, int(center_y - new_height / 2.0))
        right_bottom_x = min(src_w - 1, int(center_x + new_width / 2.0))
        right_bottom_y = min(src_h - 1, int(center_y + new_height / 2.0))
        if right_bottom_x > left_top_x and right_bottom_y > left_top_y:
            crop = rgb[left_top_y : right_bottom_y + 1, left_top_x : right_bottom_x + 1]
        else:
            crop = rgb
    else:
        crop = rgb

    pil_crop = Image.fromarray(crop).resize((out_size, out_size), Image.Resampling.BILINEAR)
    rgb_resized = np.asarray(pil_crop, dtype=np.float32)
    # RGB -> BGR, retain [0.0, 255.0] range per upstream Silent-Face-Anti-Spoofing functional.py
    return rgb_resized[:, :, ::-1].copy()


class PassiveLivenessDetector:
    """
    Silent-Face-Anti-Spoofing MiniFASNetV2 (Apache 2.0) via ONNX Runtime.
    Verified against upstream minivision-ai/Silent-Face-Anti-Spoofing:
      - Input:  (1, 3, 80, 80) float32 BGR in [0, 255], 2.7x bbox scale crop
      - Output: 3-class logits; softmax index 1 = Real/Live, indices 0 & 2 = Fake/Spoof
    """

    model_version = "minifasnet-v2-apache2"

    def __init__(self, models_dir: str = "./models", threshold: float = 0.65) -> None:
        self.threshold = threshold
        self.onnx_path = Path(models_dir) / "MiniFASNetV2.onnx"
        self.model_loaded = False
        self._session = None
        if self.onnx_path.exists():
            try:
                import onnxruntime as ort  # type: ignore
                self._session = ort.InferenceSession(
                    str(self.onnx_path), providers=["CPUExecutionProvider"]
                )
                self.model_loaded = True
            except Exception:
                self.model_loaded = False

    def evaluate(
        self,
        frames: list[Image.Image],
        face_bbox: tuple[int, int, int, int] | None = None,
    ) -> PassiveLivenessResult:
        if not frames:
            return PassiveLivenessResult(
                score=0.0, passed=False, model_loaded=self.model_loaded,
                model_version=self.model_version, flags=["NO_FRAMES_PROVIDED"],
            )

        grays = [
            np.asarray(f.resize((128, 128)).convert("L"), dtype=np.float32)
            for f in frames
        ]
        temporal_diff = 0.0
        if len(grays) >= 2:
            diffs = [float(np.mean(np.abs(grays[i] - grays[i - 1]))) for i in range(1, len(grays))]
            temporal_diff = float(np.mean(diffs))

        fft_mag = np.abs(np.fft.fftshift(np.fft.fft2(grays[0])))
        center = 64
        low_band = np.mean(fft_mag[center - 16 : center + 16, center - 16 : center + 16]) + 1e-6
        high_ratio = float(np.mean(fft_mag) / low_band)

        flags: list[str] = []
        if len(grays) >= 2 and temporal_diff < 0.35:
            flags.append("STATIC_FRAMES_SUSPECTED")

        if self.model_loaded and self._session is not None:
            scores = []
            input_name = self._session.get_inputs()[0].name
            for frame in frames[:5]:
                rgb = np.asarray(frame.convert("RGB"))
                bgr_crop = _crop_with_scale(rgb, face_bbox, scale=2.7, out_size=80)
                tensor = np.transpose(bgr_crop, (2, 0, 1))[None, ...]
                logits = self._session.run(None, {input_name: tensor})[0][0]
                exp = np.exp(logits - np.max(logits))
                probs = exp / np.sum(exp)
                # Verified upstream Silent-Face-Anti-Spoofing test.py: label == 1 is Real/Live
                live_prob = float(probs[1]) if len(probs) > 1 else float(probs[0])
                scores.append(live_prob)
            final_score = float(np.mean(scores))
            passed = final_score >= self.threshold and "STATIC_FRAMES_SUSPECTED" not in flags
            if final_score < self.threshold:
                flags.append("PASSIVE_LIVENESS_FAILED")
            return PassiveLivenessResult(
                score=round(final_score, 4),
                passed=passed,
                model_loaded=True,
                model_version=self.model_version,
                signals={
                    "temporal_diff": round(temporal_diff, 3),
                    "high_freq_ratio": round(high_ratio, 4),
                    "live_prob_mean": round(final_score, 4),
                },
                flags=flags,
            )

        flags.append("PASSIVE_MODEL_WEIGHTS_NOT_INSTALLED")
        return PassiveLivenessResult(
            score=0.0,
            passed=False,
            model_loaded=False,
            model_version=f"{self.model_version}:unloaded",
            signals={"temporal_diff": round(temporal_diff, 3), "high_freq_ratio": round(high_ratio, 4)},
            flags=flags,
        )
