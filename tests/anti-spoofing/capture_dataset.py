"""
Simple authorized webcam dataset capture helper for PAD threshold calibration.
Saves photos into a local gitignored folder (NEVER committed to Git).

Usage:
  python tests/anti-spoofing/capture_dataset.py --label bona_fide --count 10
  python tests/anti-spoofing/capture_dataset.py --label print --count 10
  python tests/anti-spoofing/capture_dataset.py --label replay --count 10

Then evaluate real FAR/FRR/APCER/BPCER:
  python tests/anti-spoofing/evaluate_pad.py --dataset data/pad_eval --output docs/pad_results.json
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True, choices=["bona_fide", "print", "replay"])
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--out", type=Path, default=Path("data/pad_eval"))
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds between captures")
    args = parser.parse_args()

    import cv2  # type: ignore

    target = args.out / ("bona_fide" if args.label == "bona_fide" else f"attacks/{args.label}")
    target.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Could not open webcam (index 0). Close other camera apps and try again.")

    print(f"Capturing {args.count} image(s) for '{args.label}' into {target}")
    print("Look straight at the camera (or hold the printed/phone photo for attack samples).")
    print("Starting in 3 seconds...")
    time.sleep(3)

    saved = 0
    try:
        for i in range(1, args.count + 1):
            ok, frame = cap.read()
            if not ok:
                continue
            fname = target / f"{args.label}_{int(time.time())}_{i:02d}.jpg"
            cv2.imwrite(str(fname), frame)
            saved += 1
            print(f"  Saved {saved}/{args.count}: {fname.name}")
            time.sleep(args.delay)
    finally:
        cap.release()
    print(f"Done! Saved {saved} image(s) to {target}. Never commit real face photos to Git.")


if __name__ == "__main__":
    main()
