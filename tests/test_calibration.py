"""Unit tests for deterministic calibration, veto enforcement, and slop scanning."""

from __future__ import annotations

import unittest

from brutal_council.calibration import calibrate_verdict, detect_orthogonal_clashes, gate_exit_code
from brutal_council.directors import DIRECTORS
from brutal_council.models import CrossExamFinding, DirectorEvaluation


def _make_evals(overrides: dict[str, float] | None = None, base: float = 8.4) -> list[DirectorEvaluation]:
    overrides = overrides or {}
    out: list[DirectorEvaluation] = []
    for d in DIRECTORS:
        score = overrides.get(d.id, base)
        out.append(
            DirectorEvaluation(
                director_id=d.id,
                director_name=d.name,
                score=score,
                vote="PASS" if score >= 8.0 else ("CONDITIONAL" if score >= 6.0 else "KILL"),
                strength="Structured baseline" if score >= 7.0 else "",
                top_objection="Minor polish item" if score >= 8.0 else "Concrete blocking issue",
                concrete_fix="Apply specific diff",
                veto_triggered=score <= 5.0,
            )
        )
    return out


class CalibrationTests(unittest.TestCase):
    def test_orthogonal_veto_blocks_pass_even_with_high_mean(self) -> None:
        # 9 directors at 9.0, 1 director triggers 4.5 veto -> cannot PASS
        evals = _make_evals({"technical_realist": 4.5}, base=9.0)
        verdict, report = calibrate_verdict(evals, domain="code_pr")
        self.assertEqual(verdict, "CONDITIONAL")
        self.assertLessEqual(report.final_score, 7.5)
        self.assertIn("Technical & Domain Realist", report.veto_directors)
        self.assertTrue(report.auto_rebuild_triggered)

    def test_critical_floor_triggers_kill(self) -> None:
        evals = _make_evals({"devils_advocate": 3.0}, base=8.5)
        verdict, report = calibrate_verdict(evals, domain="software_architecture")
        self.assertEqual(verdict, "KILL")
        self.assertEqual(report.min_score, 3.0)

    def test_inflation_warning_damps_padded_consensus(self) -> None:
        evals = _make_evals({}, base=8.6)
        verdict, report = calibrate_verdict(evals, domain="general")
        self.assertIsNotNone(report.inflation_warning)
        self.assertEqual(report.final_score, 8.1)
        self.assertEqual(verdict, "PASS")

    def test_domain_weights_differentiate_outcome(self) -> None:
        # Strong growth hook, weak technical rigor
        evals = _make_evals(
            {
                "hook_attention": 9.2,
                "distribution_adoption": 9.0,
                "technical_realist": 5.8,
                "devils_advocate": 5.8,
            },
            base=7.6,
        )
        _, hook_cal = calibrate_verdict(evals, domain="growth_hooks")
        _, pr_cal = calibrate_verdict(evals, domain="code_pr")
        self.assertGreater(hook_cal.weighted_score, pr_cal.weighted_score + 0.5)

    def test_orthogonal_clashes_detected(self) -> None:
        evals = _make_evals({"hook_attention": 9.0, "design_minimalist": 4.5}, base=7.8)
        clashes = detect_orthogonal_clashes(evals)
        self.assertTrue(any("Hook & Attention Director" in c and "Design & Taste Minimalist" in c for c in clashes))

    def test_slop_warning_detected_and_gate_codes(self) -> None:
        evals = _make_evals({}, base=8.0)
        evals[0].top_objection = "Looks great overall, seamless synergy!"
        cross = CrossExamFinding(
            frontrunner_target="Draft",
            devils_advocate_attack="Clean overall.",
            score_adjustment=0.0,
        )
        _, cal = calibrate_verdict(evals, domain="writing_docs", cross_exam=cross)
        self.assertIn("looks great", cal.slop_warnings)
        self.assertIn("seamless", cal.slop_warnings)
        self.assertEqual(gate_exit_code("PASS"), 0)
        self.assertEqual(gate_exit_code("CONDITIONAL"), 1)
        self.assertEqual(gate_exit_code("KILL"), 2)


if __name__ == "__main__":
    unittest.main()
