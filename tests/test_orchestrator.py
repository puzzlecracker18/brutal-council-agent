"""Integration tests for the async 4-stage BrutalCouncilAgent orchestrator."""

from __future__ import annotations

import unittest
from typing import Any

from brutal_council.models import CouncilConfig, ImagePayload, ReviewTarget
from brutal_council.orchestrator import BrutalCouncilAgent
from brutal_council.providers.base import LLMProvider, ProviderError


class StubCouncilProvider(LLMProvider):
    """Deterministic multi-stage mock provider verifying concurrency, clustering, and rebuilds."""

    provider_name = "stub-provider"
    model_name = "stub-v1"

    def __init__(self, *, low_score: bool = False, fail_one_director: bool = False) -> None:
        super().__init__()
        self.low_score = low_score
        self.fail_one_director = fail_one_director
        self.stages_seen: list[str] = []

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image: ImagePayload | None = None,
        temperature: float = 0.25,
    ) -> dict[str, Any]:
        if "STAGE: SINGLE_DIRECTOR" in system_prompt:
            self.stages_seen.append("director")
            if self.fail_one_director and "DIRECTOR_ID: longevity" in system_prompt:
                raise ProviderError("Simulated single-director timeout")
            s = 4.5 if (self.low_score and "technical_realist" in system_prompt) else (5.5 if self.low_score else 8.4)
            return {
                "score": s,
                "vote": "KILL" if s <= 5.0 else "PASS",
                "strength": "Clean test anchor" if s >= 8.0 else "",
                "top_objection": "Missing idempotency guard on retries" if s <= 5.0 else "Minor copy polish",
                "evidence_ref": "line 42",
                "concrete_fix": "Use database unique constraint + ON CONFLICT DO NOTHING",
                "veto_triggered": s <= 5.0,
            }
        if "STAGE: CLUSTER_BLOC" in system_prompt:
            self.stages_seen.append("cluster")
            evals = []
            for line in system_prompt.splitlines():
                if line.startswith("- "):
                    did = line[2:].split(" (", 1)[0].strip()
                    evals.append({
                        "director_id": did,
                        "score": 8.2,
                        "vote": "PASS",
                        "strength": "Solid",
                        "top_objection": "Tighten wording",
                        "evidence_ref": "doc",
                        "concrete_fix": "Trim intro",
                        "veto_triggered": False,
                    })
            return {"evaluations": evals}
        if "STAGE: CANDIDATE_FILTER" in system_prompt:
            self.stages_seen.append("filter")
            return {
                "candidates": [
                    {"rank": 1, "name": "Opt A", "score": 6.2, "verdict": "CONDITIONAL", "strongest_asset": "Short", "sharpest_objection": "Needs numbers", "kill_reason": "", "required_fixes": ["Add proof"]},
                    {"rank": 2, "name": "Opt B", "score": 3.0, "verdict": "KILL", "strongest_asset": "None", "sharpest_objection": "Slop", "kill_reason": "Generic filler", "required_fixes": []},
                ]
            }
        if "STAGE: CROSS_EXAM" in system_prompt:
            self.stages_seen.append("cross_exam")
            return {
                "frontrunner_target": "Target",
                "devils_advocate_attack": "Attacked weakest retry edge case.",
                "score_adjustment": -0.2,
                "recommended_escalation": None,
            }
        if "STAGE: REBUILD" in system_prompt:
            self.stages_seen.append("rebuild")
            return {
                "title": "Hardened Solution",
                "proposal": "Transactional idempotency + strict boundary validation.",
                "addressed_defects": ["Missing idempotency guard"],
                "projected_score": 8.7,
            }
        return {}


class OrchestratorTests(unittest.TestCase):
    def test_full_pipeline_veto_triggers_rebuild(self) -> None:
        prov = StubCouncilProvider(low_score=True)
        agent = BrutalCouncilAgent(config=CouncilConfig(auto_rebuild=True), provider=prov)
        target = ReviewTarget(title="Webhook Worker", content="def process(): pass", mode="AUDIT", domain="code_pr")
        verdict = agent.evaluate_sync(target)
        self.assertEqual(len(verdict.director_evaluations), 10)
        self.assertNotEqual(verdict.verdict, "PASS")
        self.assertIsNotNone(verdict.cross_exam)
        self.assertIsNotNone(verdict.rebuilt_candidate)
        self.assertIn("rebuild", prov.stages_seen)

    def test_partial_provider_failure_degrades_gracefully(self) -> None:
        prov = StubCouncilProvider(low_score=False, fail_one_director=True)
        agent = BrutalCouncilAgent(config=CouncilConfig(auto_rebuild=False), provider=prov)
        target = ReviewTarget(title="Clean Spec", content="Bounded spec", mode="AUDIT", domain="general")
        verdict = agent.evaluate_sync(target)
        self.assertEqual(len(verdict.director_evaluations), 10)
        longevity = next(e for e in verdict.director_evaluations if e.director_id == "longevity")
        self.assertIn("Director evaluation failed", longevity.top_objection)

    def test_clustered_panel_and_filter_mode(self) -> None:
        prov = StubCouncilProvider(low_score=False)
        agent = BrutalCouncilAgent(config=CouncilConfig(clustered_panel=True), provider=prov)
        target = ReviewTarget(
            title="Hooks",
            content="[1] Opt A\n[2] Opt B",
            mode="FILTER",
            domain="growth_hooks",
            candidates=["Opt A", "Opt B"],
        )
        verdict = agent.evaluate_sync(target)
        self.assertEqual(prov.stages_seen.count("cluster"), 3)
        self.assertEqual(len(verdict.candidates), 2)
        self.assertEqual(verdict.candidates[1].verdict, "KILL")
        self.assertIsNotNone(verdict.rebuilt_candidate)


if __name__ == "__main__":
    unittest.main()
