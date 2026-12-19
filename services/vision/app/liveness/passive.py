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


class PassiveLivenessDetector:
    """
    Adapter for Silent-Face-Anti-Spoofing MiniFASNetV2 (Apache 2.0) via ONNX Runtime.
    When ONNX weights are not installed, computes honest multi-frame signal telemetry
    (temporal frame delta + high-frequency texture ratio) and explicitly sets
    model_loaded=False so callers never mistake heuristic checks for trained PAD inference.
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

    def evaluate(self, frames: list[Image.Image]) -> PassiveLivenessResult:
        if not frames:
            return PassiveLivenessResult(
                score=0.0, passed=False, model_loaded=self.model_loaded,
                model_version=self.model_version, flags=["NO_FRAMES_PROVIDED"],
            )

        grays = [
            np.asarray(f.resize((128, 128)).convert("L"), dtype=np.float32)
            for f in frames
        ]
        # Temporal motion check (catches static printed photos submitted repeatedly)
        temporal_diff = 0.0
        if len(grays) >= 2:
            diffs = [float(np.mean(np.abs(grays[i] - grays[i - 1]))) for i in range(1, len(grays))]
            temporal_diff = float(np.mean(diffs))

        # High-frequency FFT energy ratio (screen moire / print artifact indicator)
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
                rgb = np.asarray(frame.resize((80, 80)), dtype=np.float32)
                tensor = np.transpose(rgb, (2, 0, 1))[None, ...]
                logits = self._session.run(None, {input_name: tensor})[0][0]
                exp = np.exp(logits - np.max(logits))
                probs = exp / np.sum(exp)
                # Index 1 corresponds to live/bona fide class in MiniFASNetV2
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
                signals={"temporal_diff": round(temporal_diff, 3), "high_freq_ratio": round(high_ratio, 4)},
                flags=flags,
            )

        # Honest fallback: model weights missing; do NOT fabricate a trained PAD pass score.
        flags.append("PASSIVE_MODEL_WEIGHTS_NOT_INSTALLED")
        return PassiveLivenessResult(
            score=0.0,
            passed=False,
            model_loaded=False,
            model_version=f"{self.model_version}:unloaded",
            signals={"temporal_diff": round(temporal_diff, 3), "high_freq_ratio": round(high_ratio, 4)},
            flags=flags,
        )
