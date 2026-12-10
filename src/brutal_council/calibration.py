"""Deterministic scoring calibration, orthogonal veto locks, and anti-slop audits."""

from __future__ import annotations

import statistics

from brutal_council.directors import DOMAIN_WEIGHTS, ORTHOGONAL_CONFLICT_PAIRS
from brutal_council.models import (
    CalibrationReport,
    CrossExamFinding,
    DirectorEvaluation,
    DomainId,
    VerdictLabel,
)

SLOP_PHRASES: tuple[str, ...] = (
    "looks great",
    "great start",
    "nice foundation",
    "solid effort",
    "make it pop",
    "game-changing",
    "revolutionary",
    "seamless",
    "synergy",
    "delve",
    "empower",
)


def scan_slop_phrases(texts: list[str]) -> list[str]:
    """Detect generic sycophantic filler or vague vibe phrases."""
    blob = " ".join(texts).lower()
    return [phrase for phrase in SLOP_PHRASES if phrase in blob]


def detect_orthogonal_clashes(evals: list[DirectorEvaluation]) -> list[str]:
    """Flag sharp disagreements (>= 2.5 score delta) across paired orthogonal directors."""
    by_id = {ev.director_id: ev for ev in evals}
    clashes: list[str] = []
    for d_left, d_right, desc in ORTHOGONAL_CONFLICT_PAIRS:
        left_ev = by_id.get(d_left)
        right_ev = by_id.get(d_right)
        if not left_ev or not right_ev:
            continue
        delta = abs(left_ev.score - right_ev.score)
        if delta >= 2.5 or (left_ev.score >= 7.5 and right_ev.score <= 5.5) or (right_ev.score >= 7.5 and left_ev.score <= 5.5):
            clashes.append(
                f"{desc}: {left_ev.director_name} ({left_ev.score:.1f}) vs {right_ev.director_name} ({right_ev.score:.1f})"
            )
    return clashes


def calibrate_verdict(
    evals: list[DirectorEvaluation],
    domain: DomainId,
    cross_exam: CrossExamFinding | None = None,
    strict_veto_threshold: float = 5.0,
) -> tuple[VerdictLabel, CalibrationReport]:
    """
    Compute domain-weighted score, enforce orthogonal vetoes, detect score inflation,
    and return the authoritative (VerdictLabel, CalibrationReport).
    """
    if not evals:
        empty_report = CalibrationReport(
            raw_mean=0.0,
            weighted_score=0.0,
            final_score=0.0,
            spread=0.0,
            min_score=0.0,
            max_score=0.0,
            veto_directors=[],
            slop_warnings=["No director evaluations produced."],
            inflation_warning=None,
            consensus_index=0.0,
            auto_rebuild_triggered=True,
        )
        return "KILL", empty_report

    weights = DOMAIN_WEIGHTS.get(domain, DOMAIN_WEIGHTS["general"])
    scores = [ev.score for ev in evals]
    raw_mean = sum(scores) / len(scores)

    weighted_sum = sum(ev.score * weights.get(ev.director_id, 1.0) for ev in evals)
    weight_total = sum(weights.get(ev.director_id, 1.0) for ev in evals)
    weighted_score = weighted_sum / weight_total if weight_total > 0 else raw_mean

    adjustment = cross_exam.score_adjustment if cross_exam else 0.0
    final_score = max(0.0, min(10.0, round(weighted_score + adjustment, 2)))

    min_score = min(scores)
    max_score = max(scores)
    spread = round(max_score - min_score, 2)
    stdev = statistics.pstdev(scores) if len(scores) > 1 else 0.0
    consensus_index = round(max(0.0, min(1.0, 1.0 - (stdev / 4.0))), 2)

    veto_directors = [
        ev.director_name
        for ev in evals
        if ev.veto_triggered or ev.score <= strict_veto_threshold
    ]

    slop_warnings = scan_slop_phrases(
        [ev.top_objection for ev in evals]
        + [ev.concrete_fix for ev in evals]
        + ([cross_exam.devils_advocate_attack] if cross_exam else [])
    )

    inflation_warning: str | None = None
    if raw_mean >= 8.35 and spread < 1.2:
        inflation_warning = (
            f"Sycophancy / groupthink alert: mean={raw_mean:.2f} with narrow spread={spread:.2f} "
            "across 10 directors. Applying stricter veto sensitivity."
        )
        # Mild mathematical damping when consensus looks uncritically padded
        final_score = round(max(0.0, final_score - 0.5), 2)

    # Hard orthogonal veto lock: cannot PASS with an unresolved critical veto
    if min_score <= 3.5 or final_score < 6.0:
        verdict: VerdictLabel = "KILL"
    elif veto_directors:
        # Cap at CONDITIONAL (7.5 max) whenever any director triggered a veto
        final_score = min(final_score, 7.5)
        verdict = "CONDITIONAL"
    elif final_score >= 8.0 and (not cross_exam or cross_exam.recommended_escalation != "KILL"):
        verdict = "PASS"
    elif final_score >= 6.0:
        verdict = "CONDITIONAL"
    else:
        verdict = "KILL"

    if cross_exam and cross_exam.recommended_escalation == "KILL" and verdict == "PASS":
        final_score = min(final_score, 7.4)
        verdict = "CONDITIONAL"

    auto_rebuild = verdict == "KILL" or final_score < 7.5 or bool(veto_directors)

    report = CalibrationReport(
        raw_mean=round(raw_mean, 2),
        weighted_score=round(weighted_score, 2),
        final_score=final_score,
        spread=spread,
        min_score=round(min_score, 2),
        max_score=round(max_score, 2),
        veto_directors=veto_directors,
        slop_warnings=slop_warnings,
        inflation_warning=inflation_warning,
        consensus_index=consensus_index,
        auto_rebuild_triggered=auto_rebuild,
    )
    return verdict, report


def gate_exit_code(verdict: VerdictLabel) -> int:
    """Return CI exit code corresponding to a Council verdict."""
    if verdict == "PASS":
        return 0
    if verdict == "CONDITIONAL":
        return 1
    return 2
