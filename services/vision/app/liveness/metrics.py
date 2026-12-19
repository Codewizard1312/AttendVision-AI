from __future__ import annotations

from dataclasses import dataclass


@dataclass
class BiometricEvaluationReport:
    threshold: float
    far: float       # False Acceptance Rate (impostor accepted)
    frr: float       # False Rejection Rate (genuine rejected)
    apcer: float     # Attack Presentation Classification Error Rate
    bpcer: float     # Bona fide Presentation Classification Error Rate
    acer: float      # Average Classification Error Rate = (APCER + BPCER) / 2
    ftar: float      # Failure To Acquire Rate
    sample_counts: dict[str, int]


def compute_evaluation_metrics(
    genuine_scores: list[float],
    impostor_scores: list[float],
    bona_fide_liveness_scores: list[float],
    attack_liveness_scores: list[float],
    match_threshold: float,
    liveness_threshold: float,
    failed_acquisitions: int = 0,
    total_attempts: int = 0,
) -> BiometricEvaluationReport:
    far = (
        sum(1 for s in impostor_scores if s >= match_threshold) / len(impostor_scores)
        if impostor_scores else 0.0
    )
    frr = (
        sum(1 for s in genuine_scores if s < match_threshold) / len(genuine_scores)
        if genuine_scores else 0.0
    )
    apcer = (
        sum(1 for s in attack_liveness_scores if s >= liveness_threshold) / len(attack_liveness_scores)
        if attack_liveness_scores else 0.0
    )
    bpcer = (
        sum(1 for s in bona_fide_liveness_scores if s < liveness_threshold) / len(bona_fide_liveness_scores)
        if bona_fide_liveness_scores else 0.0
    )
    acer = (apcer + bpcer) / 2.0
    ftar = (failed_acquisitions / total_attempts) if total_attempts > 0 else 0.0

    return BiometricEvaluationReport(
        threshold=match_threshold,
        far=round(far, 5),
        frr=round(frr, 5),
        apcer=round(apcer, 5),
        bpcer=round(bpcer, 5),
        acer=round(acer, 5),
        ftar=round(ftar, 5),
        sample_counts={
            "genuine": len(genuine_scores),
            "impostor": len(impostor_scores),
            "bona_fide": len(bona_fide_liveness_scores),
            "attacks": len(attack_liveness_scores),
            "failed_acquisitions": failed_acquisitions,
            "total_attempts": total_attempts,
        },
    )
