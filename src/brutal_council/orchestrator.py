"""
Autonomous 4-Stage Multi-Director Adversarial Orchestrator (`BrutalCouncilAgent`).

Pipeline:
  Stage 1: Parallel 10-Director independent critiques (`asyncio.gather` + semaphore)
  Stage 2: Orthogonal clash scan + Devil's Advocate targeted cross-examination
  Stage 3: Deterministic domain weighting, hard veto lock, and sycophancy audit
  Stage 4: Automatic constraint-hardened REBUILD synthesis when score < 7.5 or KILL
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from brutal_council.calibration import calibrate_verdict, detect_orthogonal_clashes
from brutal_council.directors import DIRECTORS, DOMAIN_WEIGHTS
from brutal_council.models import (
    CandidateEvaluation,
    CouncilConfig,
    CouncilVerdict,
    CrossExamFinding,
    DirectorEvaluation,
    DirectorSpec,
    RebuiltCandidate,
    ReviewTarget,
    VerdictLabel,
)
from brutal_council.providers import create_provider
from brutal_council.providers.base import LLMProvider, ProviderError


def _clamp_score(raw: Any, default: float = 6.0) -> float:
    try:
        val = float(raw)
    except (TypeError, ValueError):
        val = default
    return round(max(0.0, min(10.0, val)), 1)


def _normalize_vote(raw: Any, score: float) -> VerdictLabel:
    upper = str(raw or "").upper().strip()
    if upper in {"PASS", "CONDITIONAL", "KILL"}:
        return upper  # type: ignore[return-value]
    if score >= 8.0:
        return "PASS"
    if score >= 6.0:
        return "CONDITIONAL"
    return "KILL"


class BrutalCouncilAgent:
    """Orchestrates parallel 10-director reviews, Devil's Advocate attacks, and calibration."""

    def __init__(
        self,
        config: CouncilConfig | None = None,
        provider: LLMProvider | None = None,
    ) -> None:
        self.config = config or CouncilConfig()
        self._injected_provider = provider

    def _build_director_prompts(
        self,
        spec: DirectorSpec,
        target: ReviewTarget,
    ) -> tuple[str, str]:
        system_prompt = (
            f"STAGE: SINGLE_DIRECTOR\n"
            f"DIRECTOR_ID: {spec.id}\n"
            f"DIRECTOR_NAME: {spec.name}\n"
            f"MANDATE: {spec.mandate}\n"
            f"SIGNATURE_QUESTION: {spec.signature_question}\n"
            f"VETO_TRIGGERS: {'; '.join(spec.veto_triggers)}\n"
            "CALIBRATION RULES:\n"
            "- Never use compliment sandwiches or buzzwords (seamless, revolutionary, game-changing, looks great).\n"
            "- 9-10 is rare (<15%); 8 is shippable; 6-7 is CONDITIONAL with exact fix; 0-5 is KILL.\n"
            "- If a critical flaw triggers your veto, set veto_triggered=true and score <= 5.0.\n"
            'Respond ONLY with JSON: {"score": number, "vote": "PASS"|"CONDITIONAL"|"KILL", '
            '"strength": string, "top_objection": string, "evidence_ref": string, '
            '"concrete_fix": string, "veto_triggered": boolean}.'
        )
        user_prompt = (
            f"TARGET TITLE: {target.title}\n"
            f"EXECUTION MODE: {target.mode}\n"
            f"DOMAIN: {target.domain}\n"
            + (f"EXTRA CONTEXT: {target.context}\n" if target.context else "")
            + f"\n--- ARTIFACT TO AUDIT ---\n{target.content}"
        )
        return system_prompt, user_prompt

    async def _run_single_director(
        self,
        sem: asyncio.Semaphore,
        provider: LLMProvider,
        spec: DirectorSpec,
        target: ReviewTarget,
    ) -> DirectorEvaluation:
        sys_p, usr_p = self._build_director_prompts(spec, target)
        async with sem:
            try:
                data = await provider.complete_json(
                    system_prompt=sys_p,
                    user_prompt=usr_p,
                    image=target.image,
                    temperature=0.2,
                )
            except ProviderError as exc:
                return DirectorEvaluation(
                    director_id=spec.id,
                    director_name=spec.name,
                    score=6.0,
                    vote="CONDITIONAL",
                    strength="Not evaluated due to upstream error.",
                    top_objection=f"Director evaluation failed: {exc}",
                    evidence_ref="provider_error",
                    concrete_fix="Re-run with healthy provider quota or verify target payload.",
                    veto_triggered=False,
                )

        score = _clamp_score(data.get("score"), 6.0)
        veto = bool(data.get("veto_triggered", False)) or score <= self.config.strict_veto_threshold
        vote = _normalize_vote(data.get("vote"), score)
        return DirectorEvaluation(
            director_id=spec.id,
            director_name=spec.name,
            score=score,
            vote=vote,
            strength=str(data.get("strength", "")).strip(),
            top_objection=str(data.get("top_objection", "No objection supplied.")).strip(),
            evidence_ref=str(data.get("evidence_ref", "")).strip(),
            concrete_fix=str(data.get("concrete_fix", "")).strip(),
            veto_triggered=veto,
        )

    async def _run_clustered_directors(
        self,
        sem: asyncio.Semaphore,
        provider: LLMProvider,
        target: ReviewTarget,
    ) -> list[DirectorEvaluation]:
        """Execute 4 orthogonal bloc calls (10 directors total) for tight token/rate budgets."""
        clusters = (
            ("Attention & Craft", DIRECTORS[0:4]),
            ("Engineering & Risk", (DIRECTORS[4], DIRECTORS[6], DIRECTORS[9])),
            ("Market & Outsider", (DIRECTORS[5], DIRECTORS[7], DIRECTORS[8])),
        )

        async def _run_bloc(bloc_name: str, specs: tuple[DirectorSpec, ...]) -> list[DirectorEvaluation]:
            spec_lines = "\n".join(
                f"- {s.id} ({s.name}): {s.mandate} [Veto: {'; '.join(s.veto_triggers)}]"
                for s in specs
            )
            sys_p = (
                f"STAGE: CLUSTER_BLOC ({bloc_name})\n"
                "Evaluate independently under EACH listed director without polite inflation:\n"
                f"{spec_lines}\n"
                'Respond ONLY with JSON: {"evaluations": [{"director_id": string, "score": number, '
                '"vote": "PASS"|"CONDITIONAL"|"KILL", "strength": string, "top_objection": string, '
                '"evidence_ref": string, "concrete_fix": string, "veto_triggered": boolean}]}.'
            )
            usr_p = f"TITLE: {target.title}\nMODE: {target.mode}\nDOMAIN: {target.domain}\n\n{target.content}"
            async with sem:
                raw = await provider.complete_json(
                    system_prompt=sys_p,
                    user_prompt=usr_p,
                    image=target.image,
                    temperature=0.2,
                )
            by_id = {str(e.get("director_id")): e for e in (raw.get("evaluations") or [])}
            out: list[DirectorEvaluation] = []
            for s in specs:
                d = by_id.get(s.id, {})
                score = _clamp_score(d.get("score"), 6.0)
                out.append(
                    DirectorEvaluation(
                        director_id=s.id,
                        director_name=s.name,
                        score=score,
                        vote=_normalize_vote(d.get("vote"), score),
                        strength=str(d.get("strength", "")),
                        top_objection=str(d.get("top_objection", "Requires sharper verification.")),
                        evidence_ref=str(d.get("evidence_ref", "")),
                        concrete_fix=str(d.get("concrete_fix", "")),
                        veto_triggered=bool(d.get("veto_triggered", False))
                        or score <= self.config.strict_veto_threshold,
                    )
                )
            return out

        blocs = await asyncio.gather(*(_run_bloc(name, specs) for name, specs in clusters))
        flattened = [ev for sub in blocs for ev in sub]
        order = {d.id: d.index for d in DIRECTORS}
        flattened.sort(key=lambda e: order[e.director_id])
        return flattened

    async def _run_candidate_filter(
        self,
        sem: asyncio.Semaphore,
        provider: LLMProvider,
        target: ReviewTarget,
    ) -> list[CandidateEvaluation]:
        if len(target.candidates) < 2:
            return []
        sys_p = (
            "STAGE: CANDIDATE_FILTER\n"
            f"DOMAIN: {target.domain}\n"
            "Evaluate and rank EVERY candidate below ruthlessly across the 10-director criteria.\n"
            "Never create an agreeable tie: kill weak or generic options explicitly and pick at most 1-2 survivors (>= 8.0).\n"
            'Respond ONLY with JSON: {"candidates": [{"index": number, "name": string, "score": number, '
            '"verdict": "PASS"|"CONDITIONAL"|"KILL", "strongest_asset": string, '
            '"sharpest_objection": string, "kill_reason": string, "required_fixes": [string]}]}.'
        )
        usr_p = (
            f"TARGET: {target.title}\n"
            + "\n".join(f"[{idx + 1}] {c}" for idx, c in enumerate(target.candidates))
            + (f"\n\nCONTEXT:\n{target.context}" if target.context else "")
        )
        async with sem:
            data = await provider.complete_json(
                system_prompt=sys_p,
                user_prompt=usr_p,
                image=target.image,
                temperature=0.25,
            )

        items: list[CandidateEvaluation] = []
        raw_cands = data.get("candidates") or []
        for idx, c in enumerate(raw_cands, start=1):
            score = _clamp_score(c.get("score"), 5.5)
            verdict = _normalize_vote(c.get("verdict"), score)
            items.append(
                CandidateEvaluation(
                    rank=int(c.get("rank", idx)),
                    name=str(c.get("name", f"Candidate {idx}")),
                    score=score,
                    verdict=verdict,
                    strongest_asset=str(c.get("strongest_asset", "")),
                    sharpest_objection=str(c.get("sharpest_objection", "")),
                    kill_reason=str(c.get("kill_reason", "")),
                    required_fixes=[str(f) for f in (c.get("required_fixes") or [])],
                )
            )
        items.sort(key=lambda x: x.score, reverse=True)
        for rank, item in enumerate(items, start=1):
            item.rank = rank
        return items

    async def _run_cross_examination(
        self,
        sem: asyncio.Semaphore,
        provider: LLMProvider,
        target: ReviewTarget,
        evals: list[DirectorEvaluation],
        candidates: list[CandidateEvaluation],
    ) -> CrossExamFinding:
        clashes = detect_orthogonal_clashes(evals)
        summary_lines = [
            f"- {ev.director_name}: {ev.score}/10 ({ev.vote}) | Objection: {ev.top_objection}"
            for ev in evals
        ]
        frontrunner = candidates[0].name if candidates else target.title
        sys_p = (
            "STAGE: CROSS_EXAM\n"
            "You are Director #10 (Ruthless Devil's Advocate) conducting Stage 2 Cross-Examination.\n"
            "Attack the highest-scoring favorite/frontrunner specifically using weak points exposed by other directors.\n"
            'Respond ONLY with JSON: {"frontrunner_target": string, "devils_advocate_attack": string, '
            '"score_adjustment": number (-2.0 to 0.5), "recommended_escalation": "PASS"|"CONDITIONAL"|"KILL"|null}.'
        )
        usr_p = (
            f"FRONTRUNNER: {frontrunner}\nDOMAIN: {target.domain}\nMODE: {target.mode}\n"
            "STAGE 1 FINDINGS:\n" + "\n".join(summary_lines)
            + ("\nORTHOGONAL CLASHES:\n" + "\n".join(clashes) if clashes else "")
        )
        async with sem:
            data = await provider.complete_json(system_prompt=sys_p, user_prompt=usr_p, temperature=0.2)

        adj = max(-3.0, min(1.0, float(data.get("score_adjustment", 0.0) or 0.0)))
        esc_raw = data.get("recommended_escalation")
        esc: VerdictLabel | None = (
            str(esc_raw).upper()  # type: ignore[assignment]
            if str(esc_raw or "").upper() in {"PASS", "CONDITIONAL", "KILL"}
            else None
        )
        return CrossExamFinding(
            frontrunner_target=str(data.get("frontrunner_target", frontrunner)),
            devils_advocate_attack=str(
                data.get("devils_advocate_attack", "Attacked core assumptions for single-point failure risks.")
            ),
            orthogonal_clashes=clashes,
            score_adjustment=round(adj, 2),
            recommended_escalation=esc,
        )

    async def _run_rebuild(
        self,
        sem: asyncio.Semaphore,
        provider: LLMProvider,
        target: ReviewTarget,
        fixes: list[str],
    ) -> RebuiltCandidate:
        sys_p = (
            "STAGE: REBUILD\n"
            "The submitted options or artifact failed the Brutal Council quality bar (< 7.5 or KILL).\n"
            "Discard weak framing, treat every listed defect as an explicit negative constraint, and synthesize "
            "ONE high-conviction rebuilt contender targeting >= 8.5/10.\n"
            'Respond ONLY with JSON: {"title": string, "proposal": string, '
            '"addressed_defects": [string], "projected_score": number}.'
        )
        usr_p = (
            f"TARGET: {target.title}\nDOMAIN: {target.domain}\n"
            f"DEFECTS TO ELIMINATE:\n" + "\n".join(f"- {f}" for f in fixes[:8])
            + f"\n\nORIGINAL INPUT:\n{target.content[:6000]}"
        )
        async with sem:
            data = await provider.complete_json(system_prompt=sys_p, user_prompt=usr_p, temperature=0.35)
        return RebuiltCandidate(
            title=str(data.get("title", "Constraint-Hardened Rebuild")),
            proposal=str(data.get("proposal", "Rebuilt candidate satisfying all council constraints.")),
            addressed_defects=[str(d) for d in (data.get("addressed_defects") or fixes[:4])],
            projected_score=_clamp_score(data.get("projected_score"), 8.4),
        )

    async def evaluate(self, target: ReviewTarget) -> CouncilVerdict:
        """Execute the complete 4-stage Brutal Council review asynchronously."""
        t0 = time.perf_counter()
        provider = self._injected_provider or create_provider(self.config)
        owns_provider = self._injected_provider is None
        sem = asyncio.Semaphore(self.config.max_concurrency)

        try:
            # Stage 1: Parallel 10-director review (+ candidate filtering if FILTER mode)
            if self.config.clustered_panel and provider.provider_name != "offline-forensic":
                dir_task = self._run_clustered_directors(sem, provider, target)
            else:
                dir_task = asyncio.gather(
                    *(self._run_single_director(sem, provider, spec, target) for spec in DIRECTORS)
                )

            if target.mode == "FILTER" and len(target.candidates) >= 2:
                evals, candidates = await asyncio.gather(
                    dir_task,
                    self._run_candidate_filter(sem, provider, target),
                )
            else:
                evals = list(await dir_task)
                candidates = []

            # Stage 2: Devil's Advocate cross-examination + orthogonal clash check
            cross_exam = await self._run_cross_examination(
                sem, provider, target, evals, candidates
            )

            # Stage 3: Deterministic mathematical calibration & hard veto lock
            verdict, calibration = calibrate_verdict(
                evals,
                domain=target.domain,
                cross_exam=cross_exam,
                strict_veto_threshold=self.config.strict_veto_threshold,
            )

            # In FILTER mode, also surface candidate-level score ceiling when all candidates died
            if candidates:
                top_cand = candidates[0]
                if top_cand.score < 7.5 and verdict == "PASS":
                    verdict = "CONDITIONAL"
                    calibration.auto_rebuild_triggered = True

            # Aggregate prioritized fixes sorted by weighted domain severity
            weights = DOMAIN_WEIGHTS.get(target.domain, DOMAIN_WEIGHTS["general"])
            prioritized = sorted(
                evals,
                key=lambda e: (e.score, -weights.get(e.director_id, 1.0)),
            )
            required_fixes: list[str] = []
            for ev in prioritized:
                if ev.score < 8.0 or ev.veto_triggered:
                    tag = "P0-VETO" if ev.veto_triggered else "P1"
                    fix_txt = ev.concrete_fix or ev.top_objection
                    line = f"[{tag} | {ev.director_name} ({ev.score:.1f}/10)] {fix_txt}"
                    if line not in required_fixes:
                        required_fixes.append(line)

            preservation_notes = [
                f"{ev.director_name}: {ev.strength}"
                for ev in evals
                if ev.score >= 8.0 and ev.strength
            ][:4]

            # Stage 4: Auto-Rebuild when enabled & nothing cleared threshold
            rebuilt: RebuiltCandidate | None = None
            if self.config.auto_rebuild and calibration.auto_rebuild_triggered:
                rebuilt = await self._run_rebuild(sem, provider, target, required_fixes)

            # Executive synthesis diagnosis
            worst = prioritized[0]
            if verdict == "PASS":
                diagnosis = (
                    f"Cleared domain-weighted bar ({calibration.final_score}/10) with zero active vetoes. "
                    f"Lowest check: {worst.director_name} at {worst.score:.1f}/10 ({worst.top_objection})."
                )
            else:
                veto_note = (
                    f" Vetoes triggered by {', '.join(calibration.veto_directors)}."
                    if calibration.veto_directors
                    else ""
                )
                diagnosis = (
                    f"Blocked at {calibration.final_score}/10 ({verdict}).{veto_note} "
                    f"Primary defect from {worst.director_name}: {worst.top_objection}"
                )

            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            return CouncilVerdict(
                target_title=target.title,
                mode=target.mode,
                domain=target.domain,
                provider_used=provider.provider_name,
                model_used=provider.model_name,
                verdict=verdict,
                overall_score=calibration.final_score,
                executive_diagnosis=diagnosis,
                director_evaluations=evals,
                candidates=candidates,
                cross_exam=cross_exam,
                calibration=calibration,
                required_fixes=required_fixes,
                preservation_notes=preservation_notes,
                rebuilt_candidate=rebuilt,
                latency_ms=elapsed_ms,
            )
        finally:
            if owns_provider:
                await provider.aclose()

    def evaluate_sync(self, target: ReviewTarget) -> CouncilVerdict:
        """Synchronous convenience wrapper around `evaluate()`."""
        return asyncio.run(self.evaluate(target))
