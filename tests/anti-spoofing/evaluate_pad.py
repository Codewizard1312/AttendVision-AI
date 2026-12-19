"""
AttendVision AI — Authorized PAD & 1:1 Biometric Evaluation Harness
Evaluates REAL YuNet + SFace (MIT) + MiniFASNetV2 (Apache 2.0) ONNX inference on an
authorized validation dataset organized as:

  <dataset_dir>/
    bona_fide/            # Live face images of consenting subjects
    attacks/
      print/              # Printed photo attack images
      replay/             # Screen/video replay attack images
    pairs.json            # Optional: [{"img_a": "...", "img_b": "...", "genuine": true}, ...]

Or run `--self-test` to verify the harness pipeline and measure blank-frame CPU latency
without using any real biometric data.

Never fabricates metrics or claims accuracy without authorized validation data.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
VISION_DIR = REPO_ROOT / "services" / "vision"
if str(VISION_DIR) not in sys.path:
    sys.path.insert(0, str(VISION_DIR))

from app.liveness.metrics import compute_evaluation_metrics
from app.liveness.passive import PassiveLivenessDetector
from app.pipeline.embeddings import OpenCVYuNetSFaceProvider, cosine_similarity
from app.pipeline.quality import assess_frame_quality

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _iter_images(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    return sorted(p for p in folder.rglob("*") if p.suffix.lower() in IMAGE_EXTS)


def _evaluate_dataset(
    dataset_dir: Path,
    models_dir: Path,
    match_threshold: float,
    liveness_threshold: float,
    output_json: Path | None,
) -> dict:
    provider = OpenCVYuNetSFaceProvider(models_dir=str(models_dir))
    passive = PassiveLivenessDetector(models_dir=str(models_dir), threshold=liveness_threshold)
    if not provider.weights_loaded or not passive.model_loaded:
        raise RuntimeError(
            f"Models not loaded from {models_dir}. "
            "Run infrastructure/scripts/download_models.ps1 first."
        )

    bona_fide_scores: list[float] = []
    attack_scores: list[float] = []
    genuine_scores: list[float] = []
    impostor_scores: list[float] = []
    latencies_ms: list[float] = []
    failed_acquisitions = 0
    total_attempts = 0
    attack_breakdown: dict[str, list[float]] = {}

    def score_liveness_file(img_path: Path) -> float | None:
        nonlocal failed_acquisitions, total_attempts
        total_attempts += 1
        img = Image.open(img_path).convert("RGB")
        t0 = time.perf_counter()
        q = assess_frame_quality(img)
        count, _emb, bbox, _codes = provider.detect_and_embed_with_bbox(img)
        if not q.passed or count != 1:
            failed_acquisitions += 1
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            return None
        pad = passive.evaluate([img], face_bbox=bbox)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        return pad.score

    for p in _iter_images(dataset_dir / "bona_fide"):
        s = score_liveness_file(p)
        if s is not None:
            bona_fide_scores.append(s)

    attacks_root = dataset_dir / "attacks"
    if attacks_root.exists():
        for subdir in sorted(d for d in attacks_root.iterdir() if d.is_dir()):
            scores = []
            for p in _iter_images(subdir):
                s = score_liveness_file(p)
                if s is not None:
                    scores.append(s)
                    attack_scores.append(s)
            attack_breakdown[subdir.name] = scores

    pairs_file = dataset_dir / "pairs.json"
    if pairs_file.exists():
        pairs = json.loads(pairs_file.read_text(encoding="utf-8"))
        emb_cache: dict[str, list[float] | None] = {}
        for pair in pairs:
            for key in ("img_a", "img_b"):
                rel = pair[key]
                if rel not in emb_cache:
                    img = Image.open(dataset_dir / rel).convert("RGB")
                    c, emb, _bbox, _ = provider.detect_and_embed_with_bbox(img)
                    emb_cache[rel] = emb if c == 1 else None
            ea, eb = emb_cache[pair["img_a"]], emb_cache[pair["img_b"]]
            if ea is None or eb is None:
                continue
            sim = cosine_similarity(ea, eb)
            if pair.get("genuine"):
                genuine_scores.append(sim)
            else:
                impostor_scores.append(sim)

    report = compute_evaluation_metrics(
        genuine_scores=genuine_scores,
        impostor_scores=impostor_scores,
        bona_fide_liveness_scores=bona_fide_scores,
        attack_liveness_scores=attack_scores,
        match_threshold=match_threshold,
        liveness_threshold=liveness_threshold,
        failed_acquisitions=failed_acquisitions,
        total_attempts=total_attempts,
    )

    result = {
        "models_dir": str(models_dir),
        "match_threshold": match_threshold,
        "liveness_threshold": liveness_threshold,
        "metrics": report.__dict__,
        "attack_breakdown_apcer": {
            k: round(sum(1 for x in v if x >= liveness_threshold) / len(v), 5) if v else None
            for k, v in attack_breakdown.items()
        },
        "latency_ms": {
            "count": len(latencies_ms),
            "mean": round(statistics.mean(latencies_ms), 2) if latencies_ms else None,
            "p95": round(sorted(latencies_ms)[int(0.95 * (len(latencies_ms) - 1))], 2) if latencies_ms else None,
        },
    }
    if output_json:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def _run_self_test(models_dir: Path) -> dict:
    provider = OpenCVYuNetSFaceProvider(models_dir=str(models_dir))
    passive = PassiveLivenessDetector(models_dir=str(models_dir))
    assert provider.weights_loaded, "YuNet/SFace weights not loaded"
    assert passive.model_loaded, "MiniFASNetV2 weights not loaded"

    latencies = []
    for brightness in (90, 125, 160):
        img = Image.fromarray(np.full((320, 320, 3), brightness, dtype=np.uint8), mode="RGB")
        t0 = time.perf_counter()
        _c, _e, bbox, codes = provider.detect_and_embed_with_bbox(img)
        pad = passive.evaluate([img], face_bbox=bbox)
        latencies.append((time.perf_counter() - t0) * 1000.0)
        assert "NO_FACE_DETECTED" in codes
        assert 0.0 <= pad.score <= 1.0

    return {
        "mode": "self_test_synthetic_blank_frames",
        "note": "Verifies live ONNX pipeline execution only. NOT a real accuracy or FAR/FRR/APCER measurement.",
        "face_model_loaded": provider.weights_loaded,
        "passive_liveness_loaded": passive.model_loaded,
        "frames_tested": len(latencies),
        "mean_latency_ms": round(statistics.mean(latencies), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="AttendVision AI PAD & Biometric Evaluation Harness")
    parser.add_argument("--dataset", type=Path, help="Path to authorized validation dataset directory")
    parser.add_argument("--models-dir", type=Path, default=VISION_DIR / "models")
    parser.add_argument("--match-threshold", type=float, default=0.55)
    parser.add_argument("--liveness-threshold", type=float, default=0.65)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--self-test", action="store_true", help="Run synthetic blank-frame pipeline smoke test")
    args = parser.parse_args()

    if args.self_test:
        print(json.dumps(_run_self_test(args.models_dir), indent=2))
        return
    if not args.dataset:
        parser.error("Provide --dataset <path> or --self-test")
    print(json.dumps(_evaluate_dataset(args.dataset, args.models_dir, args.match_threshold, args.liveness_threshold, args.output), indent=2))


if __name__ == "__main__":
    main()
