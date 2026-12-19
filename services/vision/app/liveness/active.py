from __future__ import annotations

from dataclasses import dataclass, field
import secrets

STANDARD_CHALLENGES = ["blink", "turn_left", "turn_right"]
ACCESSIBLE_CHALLENGES = ["hold_neutral", "subtle_nod"]


def generate_challenge_sequence(accessible_alternative: bool = False) -> list[str]:
    if accessible_alternative:
        return ["hold_neutral", "subtle_nod"]
    picked = secrets.SystemRandom().sample(STANDARD_CHALLENGES, k=2)
    return picked + ["neutral"]


@dataclass
class ActiveChallengeObservation:
    step: str
    ear_min: float | None = None      # Eye Aspect Ratio (blink < 0.21)
    yaw_degrees: float | None = None  # Negative = left, Positive = right
    pitch_degrees: float | None = None
    timestamp_ms: int | None = None


@dataclass
class ActiveLivenessResult:
    passed: bool
    completed_steps: list[str] = field(default_factory=list)
    missing_steps: list[str] = field(default_factory=list)
    reason_codes: list[str] = field(default_factory=list)


def verify_active_challenge(
    expected_steps: list[str],
    observations: list[ActiveChallengeObservation],
) -> ActiveLivenessResult:
    if not expected_steps:
        return ActiveLivenessResult(passed=False, reason_codes=["NO_EXPECTED_CHALLENGE"])
    if not observations:
        return ActiveLivenessResult(
            passed=False,
            missing_steps=list(expected_steps),
            reason_codes=["NO_CHALLENGE_OBSERVATIONS"],
        )

    # Ensure strictly non-decreasing timestamps if provided
    last_ts = -1
    for obs in observations:
        if obs.timestamp_ms is not None:
            if obs.timestamp_ms < last_ts:
                return ActiveLivenessResult(
                    passed=False,
                    missing_steps=list(expected_steps),
                    reason_codes=["CHALLENGE_OUT_OF_ORDER_TIMESTAMPS"],
                )
            last_ts = obs.timestamp_ms

    completed: list[str] = []
    idx = 0
    for expected in expected_steps:
        matched = False
        while idx < len(observations):
            obs = observations[idx]
            idx += 1
            if obs.step != expected:
                continue
            if expected == "blink":
                if obs.ear_min is not None and obs.ear_min <= 0.22:
                    matched = True
            elif expected == "turn_left":
                if obs.yaw_degrees is not None and obs.yaw_degrees <= -12.0:
                    matched = True
            elif expected == "turn_right":
                if obs.yaw_degrees is not None and obs.yaw_degrees >= 12.0:
                    matched = True
            elif expected in ("neutral", "hold_neutral"):
                if obs.yaw_degrees is not None and abs(obs.yaw_degrees) <= 10.0:
                    matched = True
            elif expected == "subtle_nod":
                if obs.pitch_degrees is not None and abs(obs.pitch_degrees) >= 5.0:
                    matched = True
            if matched:
                completed.append(expected)
                break

    missing = [s for s in expected_steps if s not in completed]
    if missing:
        return ActiveLivenessResult(
            passed=False,
            completed_steps=completed,
            missing_steps=missing,
            reason_codes=["ACTIVE_LIVENESS_INCOMPLETE"],
        )
    return ActiveLivenessResult(passed=True, completed_steps=completed)
