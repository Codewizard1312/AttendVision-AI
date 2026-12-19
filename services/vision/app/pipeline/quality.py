from __future__ import annotations

import base64
import io
from dataclasses import dataclass, field
import numpy as np
from PIL import Image


@dataclass
class FrameQualityResult:
    passed: bool
    width: int
    height: int
    brightness: float
    contrast: float
    blur_score: float
    issues: list[str] = field(default_factory=list)
    feedback: list[str] = field(default_factory=list)


def decode_image_base64(image_b64: str) -> Image.Image:
    raw = image_b64.split(",", 1)[1] if "," in image_b64 else image_b64
    data = base64.b64decode(raw)
    return Image.open(io.BytesIO(data)).convert("RGB")


def _laplacian_variance(gray: np.ndarray) -> float:
    # Pure NumPy 3x3 discrete Laplacian variance — works with or without OpenCV installed
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    padded = gray.astype(np.float32)
    lap = (
        padded[:-2, 1:-1]
        + padded[2:, 1:-1]
        + padded[1:-1, :-2]
        + padded[1:-1, 2:]
        - 4.0 * padded[1:-1, 1:-1]
    )
    return float(np.var(lap))


def assess_frame_quality(
    image: Image.Image,
    min_dim: int = 160,
    min_blur_score: float = 35.0,
    min_brightness: float = 40.0,
    max_brightness: float = 225.0,
) -> FrameQualityResult:
    width, height = image.size
    arr = np.asarray(image, dtype=np.float32)
    gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))
    blur_score = _laplacian_variance(gray)

    issues: list[str] = []
    feedback: list[str] = []

    if width < min_dim or height < min_dim:
        issues.append("LOW_RESOLUTION")
        feedback.append("Move closer to the camera so your face fills the frame.")
    if brightness < min_brightness:
        issues.append("LOW_LIGHT")
        feedback.append("Lighting is insufficient. Move to a brighter area.")
    elif brightness > max_brightness:
        issues.append("OVEREXPOSED")
        feedback.append("Image is overexposed. Avoid direct bright backlight.")
    if contrast < 12.0:
        issues.append("LOW_CONTRAST")
        feedback.append("Face detail contrast is too low or partially obstructed.")
    if blur_score < min_blur_score:
        issues.append("BLURRY_IMAGE")
        feedback.append("Hold the camera steady; the image is blurred.")

    return FrameQualityResult(
        passed=len(issues) == 0,
        width=width,
        height=height,
        brightness=round(brightness, 2),
        contrast=round(contrast, 2),
        blur_score=round(blur_score, 2),
        issues=issues,
        feedback=feedback,
    )
