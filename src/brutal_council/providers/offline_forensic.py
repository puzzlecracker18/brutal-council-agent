"""
Deterministic Offline Forensic Council Engine (`offline_forensic.py`).

Executes genuine static/structural inspection across code, UI/CSS/TSX, documentation,
marketing hooks, and candidate comparisons with zero external API keys.
"""

from __future__ import annotations

import json
import re
from typing import Any

from brutal_council.models import DirectorId, ImagePayload
from brutal_council.providers.base import LLMProvider

AI_CLICHE_PATTERNS: tuple[str, ...] = (
    "in today's fast-paced",
    "thrilled and humbled",
    "excited to announce",
    "game-changing",
    "revolutionary",
    "seamless",
    "empower",
    "elevate",
    "unlock the power",
    "delve into",
    "lorem ipsum",
)

CODE_HAZARD_RULES: tuple[tuple[str, re.Pattern[str], str, float], ...] = (
    (
        "Silent exception swallow",
        re.compile(r"(?:except(?:\s+\w+)?\s*:\s*\n\s*pass\b|catch\s*(?:\([^)]*\))?\s*\{\s*\})"),
        "Replace bare pass/empty catch blocks with structured error handling or explicit propagation.",
        3.5,
    ),
    (
        "Dynamic code execution (`eval`/`exec`)",
        re.compile(r"\b(?:eval|exec)\s*\("),
        "Remove eval/exec or replace with explicit AST/schema dispatch.",
        4.0,
    ),
    (
        "Possible SQL string interpolation",
        re.compile(r"(?:SELECT|INSERT|UPDATE|DELETE)\b[^;\n]*(?:\{[^}]+\}|%\s*s|\+\s*\w+)", re.IGNORECASE),
        "Switch raw formatted SQL queries to parameterized bindings.",
        4.5,
    ),
    (
        "Unresolved placeholder (`TODO`/`FIXME`)",
        re.compile(r"\b(?:TODO|FIXME|XXX|HACK)\b"),
        "Resolve or remove leftover placeholder markers before release.",
        1.5,
    ),
    (
        "Hardcoded secret heuristic",
        re.compile(r"""(?:api_key|secret|password|token)\s*=\s*["'][A-Za-z0-9_\-]{12,}["']""", re.IGNORECASE),
        "Move credential literals to environment variables and rotate any leaked tokens.",
        5.0,
    ),
)

UI_SLOP_RULES: tuple[tuple[str, re.Pattern[str], str, float], ...] = (
    (
        "Decorative Sparkles iconography",
        re.compile(r"\bSparkles\b"),
        "Remove generic Sparkles AI badge icon; replace with domain-accurate UI iconography or typography.",
        1.5,
    ),
    (
        "Heavy nested rounded-2xl card bloat",
        re.compile(r"rounded-2xl"),
        "Flatten nested rounded-2xl bubble boxes into crisp 1px structural divisions where appropriate.",
        1.0,
    ),
    (
        "Pill-tag soup",
        re.compile(r"rounded-full"),
        "Audit excessive rounded-full pills; reserve pills strictly for small status dots or compact toggles.",
        1.0,
    ),
    (
        "KPI dashboard box trope",
        re.compile(r"(?:kpi|stat-card|total\s+items|active\s+users)", re.IGNORECASE),
        "Delete vanity metric boxes if they push real primary content below the fold.",
        2.0,
    ),
)


def _clamp(val: float) -> float:
    return round(max(1.0, min(9.5, val)), 1)


def _find_line_refs(text: str, pattern: re.Pattern[str]) -> list[int]:
    return [idx for idx, line in enumerate(text.splitlines(), start=1) if pattern.search(line)]


class OfflineForensicProvider(LLMProvider):
    """Zero-API-key heuristic & static forensic analyzer for local audits and CI."""

    provider_name = "offline-forensic"
    model_name = "heuristic-engine-v1"

    def __init__(self, timeout_seconds: float = 30.0, max_retries: int = 0) -> None:
        super().__init__(timeout_seconds=timeout_seconds, max_retries=max_retries)

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image: ImagePayload | None = None,
        temperature: float = 0.25,
    ) -> dict[str, Any]:
        task_kind = self._detect_prompt_stage(system_prompt)
        if task_kind == "director":
            return self._evaluate_director(system_prompt, user_prompt, image)
        if task_kind == "cross_exam":
            return self._evaluate_cross_exam(user_prompt)
        if task_kind == "filter":
            return self._evaluate_filter(user_prompt)
        if task_kind == "rebuild":
            return self._synthesize_rebuild(user_prompt)
        return self._synthesize_summary(user_prompt)

    @staticmethod
    def _detect_prompt_stage(system_prompt: str) -> str:
        if "STAGE: SINGLE_DIRECTOR" in system_prompt:
            return "director"
        if "STAGE: CROSS_EXAM" in system_prompt:
            return "cross_exam"
        if "STAGE: CANDIDATE_FILTER" in system_prompt:
            return "filter"
        if "STAGE: REBUILD" in system_prompt:
            return "rebuild"
        return "summary"

    def _analyze_signals(self, text: str, image: ImagePayload | None, domain: str = "general") -> dict[str, Any]:
        marker = "--- ARTIFACT TO AUDIT ---\n"
        artifact_text = text.split(marker, 1)[1] if marker in text else text
        lower = artifact_text.lower()
        lines = artifact_text.splitlines()
        words = artifact_text.split()
        unique_ratio = len({w.lower().strip(".,:;!?()[]{}\"'`") for w in words}) / max(1, len(words))

        # Ignore quoted/negated anti-pattern examples (e.g., "forbid seamless, revolutionary")
        cliches: list[str] = []
        for phrase in AI_CLICHE_PATTERNS:
            for m in re.finditer(re.escape(phrase), lower):
                win_start = max(0, m.start() - 55)
                win_end = min(len(lower), m.end() + 25)
                window = lower[win_start:win_end]
                if any(neg in window for neg in ("never", "forbid", "avoid", "kill", "slop", "ban", "buzzword", "clich", "not ", "`", "\"")):
                    continue
                cliches.append(phrase)
                break

        code_hits: list[tuple[str, list[int], str, float]] = []
        for label, pat, fix, penalty in CODE_HAZARD_RULES:
            line_nums = _find_line_refs(artifact_text, pat)
            if line_nums:
                code_hits.append((label, line_nums[:5], fix, penalty))

        ui_hits: list[tuple[str, int, str, float]] = []
        is_ui_context = domain == "ui_ux" or bool(re.search(r"class(?:Name)?=|<\w+[^>]*>", artifact_text))
        if is_ui_context:
            for label, pat, fix, penalty in UI_SLOP_RULES:
                matches = pat.findall(artifact_text)
                threshold = 3 if label == "Pill-tag soup" else 1
                if len(matches) >= threshold:
                    ui_hits.append((label, len(matches), fix, penalty))

        non_empty = [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#!/")]
        opener = " ".join(non_empty[:2])[:140]
        max_line_len = max((len(ln) for ln in lines), default=0)
        hedging_hits = len(re.findall(r"\b(?:might|potentially|perhaps|could possibly|kind of|sort of|maybe)\b", lower))
        exclamation_count = artifact_text.count("!")
        has_numbers = bool(re.search(r"\b\d+(?:\.\d+)?%?\b", artifact_text))
        has_examples = "example" in lower or "```" in artifact_text or "|" in artifact_text
        has_constraints = any(k in lower for k in ("never", "must not", "forbid", "limit", "error", "raise", "assert"))
        has_install_or_usage = any(k in lower for k in ("install", "usage", "pip ", "npm ", "git clone", "python "))
        is_image_only = image is not None and len(words) < 55

        return {
            "word_count": len(words),
            "line_count": len(lines),
            "unique_ratio": round(unique_ratio, 2),
            "opener": opener,
            "max_line_len": max_line_len,
            "hedging_hits": hedging_hits,
            "exclamation_count": exclamation_count,
            "cliches": cliches,
            "code_hits": code_hits,
            "ui_hits": ui_hits,
            "has_numbers": has_numbers,
            "has_examples": has_examples,
            "has_constraints": has_constraints,
            "has_install_or_usage": has_install_or_usage,
            "is_image_only": is_image_only,
            "image": image,
        }

    def _evaluate_director(
        self, system_prompt: str, user_prompt: str, image: ImagePayload | None
    ) -> dict[str, Any]:
        match = re.search(r"DIRECTOR_ID:\s*([a-z_]+)", system_prompt)
        director_id: DirectorId = (match.group(1) if match else "technical_realist")  # type: ignore[assignment]
        dom_match = re.search(r"DOMAIN:\s*([a-z_]+)", user_prompt)
        domain = dom_match.group(1) if dom_match else "general"
        sig = self._analyze_signals(user_prompt, image, domain=domain)

        # Global floor check for tiny underspecified fragments
        if sig["word_count"] < 25 and not sig["image"]:
            return {
                "score": 4.8,
                "vote": "KILL",
                "strength": "Short draft.",
                "top_objection": f"Severely underspecified target ({sig['word_count']} words); lacks testable detail.",
                "evidence_ref": f"word_count={sig['word_count']}",
                "concrete_fix": "Provide complete artifact, target audience/caller, and explicit acceptance bounds.",
                "veto_triggered": True,
            }

        score = 7.6
        strength = "Grounded structure."
        objection = "Inspect edge cases prior to release."
        evidence = f"words={sig['word_count']}, lines={sig['line_count']}"
        fix = "Confirm assumptions against live input."

        if director_id == "hook_attention":
            if sig["cliches"]:
                score = 4.5
                objection = f"Scroll-killer AI opener detected: {', '.join(sig['cliches'][:2])}."
                fix = "Delete filler preamble and open immediately with concrete failure tension or metric."
            elif sig["has_numbers"] and len(sig["opener"]) > 15:
                score = 8.4
                strength = "Opening states concrete subject immediately without fluff."
                objection = "Lead line could compress further for narrow mobile preview (< 110 chars)."
                fix = f"Verify cold hook stays punchy: {sig['opener'][:75]!r}"
            else:
                score = 6.9
                objection = "Opening lacks immediate quantitative hook or urgent tension."
                fix = "Front-load one falsifiable claim, failure mode, or outcome in line 1."
            evidence = f"opener={sig['opener'][:60]!r}"

        elif director_id == "design_minimalist":
            if sig["ui_hits"]:
                top_ui = sig["ui_hits"][0]
                score = 7.4 - sum(h[3] for h in sig["ui_hits"])
                objection = f"Visual/UI slop detected: {top_ui[0]} (count={top_ui[1]})."
                evidence = f"{top_ui[0]} x{top_ui[1]}"
                fix = top_ui[2]
            elif sig["is_image_only"] and sig["image"]:
                img = sig["image"]
                score = 6.8
                objection = f"Offline mode sees image metadata only ({img.width}x{img.height}); attach vision key for full pixel audit."
                fix = "Verify contrast >= 4.5:1, zero 390px overflow, and single focal anchor."
            elif sig["exclamation_count"] >= 4:
                score = 5.8
                objection = f"Excessive punctuation noise ({sig['exclamation_count']} '!' marks) reduces authority."
                fix = "Strip decorative exclamation marks and tighten hierarchy."
            else:
                score = 8.2 if sig["has_examples"] else 7.4
                strength = "Clean structured hierarchy with scannable tables/fences."
                objection = "Check long sections so secondary details stay collapsible or secondary."
                fix = "Keep surface noise minimal; verify whitespace around tables/headings."

        elif director_id == "originality":
            if sig["cliches"]:
                score = 4.4
                objection = f"Derivative buzzwords present: {', '.join(sig['cliches'][:3])}."
                fix = f"Rewrite sentences containing {', '.join(sig['cliches'][:2])} with plain concrete nouns/verbs."
            elif sig["unique_ratio"] < 0.34 and sig["word_count"] > 120:
                score = 6.6
                objection = f"Low lexical variety (unique_ratio={sig['unique_ratio']}) suggests repetitive framing."
                fix = "Deduplicate repeated clauses and consolidate parallel bullets."
            else:
                score = 8.5 if sig["has_constraints"] else 7.5
                strength = "Distinctive non-generic framing anchored in specific constraints."
                objection = "Guard against generic abstractions in future edits."
                fix = "Preserve concrete named artifacts instead of general summaries."
            evidence = f"unique_ratio={sig['unique_ratio']}"

        elif director_id == "clarity_compression":
            if sig["word_count"] > 1400 and not sig["has_examples"]:
                score = 6.0
                objection = f"Dense prose wall ({sig['word_count']} words) lacking summary tables or code examples."
                fix = "Compress narrative paragraphs by 30% into scannable comparison tables."
            elif sig["max_line_len"] > 240 and domain != "code_pr":
                score = 6.8
                objection = f"Long unbroken line detected (max_line_len={sig['max_line_len']} chars)."
                fix = "Split dense prose blocks into short scannable bullets."
            else:
                score = 8.4 if sig["has_examples"] else 7.5
                strength = "Clean markdown/code segmentation with bounded line lengths."
                objection = "Scan nested sections once more to trim any redundant setup wording."
                fix = f"Keep sections crisp around current ratio ({sig['word_count']} words / {sig['line_count']} lines)."
            evidence = f"max_line_len={sig['max_line_len']}, has_tables_or_code={sig['has_examples']}"

        elif director_id == "technical_realist":
            if sig["code_hits"]:
                top_code = sig["code_hits"][0]
                score = 7.8 - sum(h[3] for h in sig["code_hits"])
                objection = f"Engineering hazard: {top_code[0]} at line(s) {top_code[1]}."
                evidence = f"lines {top_code[1]}"
                fix = top_code[2]
            elif sig["has_constraints"]:
                score = 8.6
                strength = "Explicit bounds, assertions, or error constraints verified in artifact."
                objection = "Ensure live runtime/API integration tests cover timeouts and retries."
                fix = "Validate boundary inputs under malformed or empty responses."
            else:
                score = 6.9
                objection = "Artifact lacks explicit error handling, invariants, or negative bounds."
                fix = "Specify exact failure behavior, rate limits, and input bounds."

        elif director_id == "distribution_adoption":
            if domain in {"code_pr", "software_architecture"}:
                score = 8.1 if sig["has_examples"] else 7.3
                strength = "Developer workflow ergonomics look clear."
                objection = "Verify caller onboarding stays quick for teams adopting the module cold."
                fix = "Document a 3-line quickstart or CI command."
            elif sig["has_install_or_usage"]:
                score = 8.5
                strength = "Clear install / usage path minimizes time-to-first-run."
                objection = "Check copy-paste commands work unchanged on both Windows and Linux."
                fix = "Keep default zero-config mode front and center."
            else:
                score = 6.5
                objection = "Unclear adoption path or missing immediate try-it workflow."
                fix = "Add copy-paste setup commands and a zero-dependency quickstart."

        elif director_id == "longevity":
            if sig["line_count"] > 500:
                score = 6.7
                objection = f"Large file footprint ({sig['line_count']} lines) risks maintenance drift."
                fix = "Split oversized blocks into smaller cohesive helpers/sub-docs."
            elif sig["code_hits"] and any("TODO" in h[0] for h in sig["code_hits"]):
                score = 6.0
                objection = "Leftover TODO/FIXME markers indicate unfinished cleanup."
                fix = "Resolve pending markers cleanly before locking release."
            else:
                score = 8.3 if sig["has_constraints"] else 7.4
                strength = "Modular boundaries avoid brittle single-purpose coupling."
                objection = "Re-audit interface schemas whenever adding future providers or modes."
                fix = "Pin schema contract tests in CI so future additions stay backwards-compatible."

        elif director_id == "skeptical_outsider":
            if not sig["has_numbers"] and not sig["has_examples"]:
                score = 6.4
                objection = "Cold reader lacks concrete metrics, runnable examples, or verification proof."
                fix = "Attach verifiable numbers, test outputs, or a concrete worked example."
            elif sig["has_numbers"] and sig["has_examples"]:
                score = 8.2
                strength = "Assertions are backed by concrete tables, numbers, or examples."
                objection = "Ensure technical acronyms are introduced clearly at first mention."
                fix = "Confirm claims match observed outputs strictly without hand-waving."
            else:
                score = 7.4
                objection = "Partially grounded, though cold readers benefit from an explicit quick summary."
                fix = "Include a concise 3-row quick reference table near the top."

        elif director_id == "human_voice":
            if sig["cliches"]:
                score = 4.5
                objection = f"Artificial PR tone detected ({', '.join(sig['cliches'][:2])})."
                fix = "Replace marketing adjectives with direct engineering statements."
            elif sig["hedging_hits"] >= 3:
                score = 6.6
                objection = f"Over-hedged phrasing ({sig['hedging_hits']} weak qualifiers) softens conviction."
                fix = "State clear tradeoffs and direct recommendations instead of 'might/potentially'."
            else:
                score = 8.1
                strength = "Direct, unvarnished engineering voice without corporate fluff."
                objection = "Verify prose stays crisp and active across secondary sections."
                fix = "Favor short active verbs over passive explanations."
            evidence = f"hedging_hits={sig['hedging_hits']}, cliches={len(sig['cliches'])}"

        elif director_id == "devils_advocate":
            if sig["code_hits"]:
                score = max(2.0, 7.2 - sum(h[3] for h in sig["code_hits"]))
                objection = f"High-probability production/audit failure: {sig['code_hits'][0][0]}."
                fix = sig["code_hits"][0][2]
            elif domain in {"ui_ux", "growth_hooks"} and not sig["has_constraints"]:
                score = 6.8
                objection = "Optimizing aesthetics without explicit failure/contrast guardrails risks ship regressions."
                fix = "Add automated multi-viewport & contrast assertions before shipping."
            else:
                score = 7.8 if sig["has_constraints"] else 6.7
                strength = "Defensive checks cover primary failure modes."
                objection = "Assumes upstream inputs/providers obey expected contracts; stress-test malformed input edge cases."
                fix = "Maintain regression tests specifically targeting partial outages and malformed payloads."

        final_s = _clamp(score)
        veto = final_s <= 5.0
        vote = "PASS" if final_s >= 8.0 else ("CONDITIONAL" if final_s >= 6.0 else "KILL")
        return {
            "score": final_s,
            "vote": vote,
            "strength": strength,
            "top_objection": objection,
            "evidence_ref": evidence,
            "concrete_fix": fix,
            "veto_triggered": veto,
        }

    def _evaluate_cross_exam(self, user_prompt: str) -> dict[str, Any]:
        lower = user_prompt.lower()
        severe = any(k in lower for k in ("critical engineering hazard", "cliché", "underspecified", "slop"))
        return {
            "frontrunner_target": "Primary Candidate / Artifact",
            "devils_advocate_attack": (
                "Offline forensic scan isolated concrete flaws that prevent unconditional shipping."
                if severe
                else "Even clean baseline drafts risk silent edge-case drift under adversarial input; verify runtime boundaries."
            ),
            "score_adjustment": -0.3 if severe else 0.0,
            "recommended_escalation": "CONDITIONAL" if severe else None,
        }

    def _evaluate_filter(self, user_prompt: str) -> dict[str, Any]:
        cand_lines = re.findall(r"\[(\d+)\]\s*(.+)", user_prompt)
        results: list[dict[str, Any]] = []
        for idx_str, text in cand_lines:
            lower = text.lower()
            score = 7.2
            issues: list[str] = []
            if any(p in lower for p in AI_CLICHE_PATTERNS):
                score -= 3.0
                issues.append("generic AI template phrasing")
            if re.search(r"\b\w+(?:ify|ly|nexus|hub)\b", lower) and len(text.split()) <= 4:
                score -= 2.2
                issues.append("clichéd SaaS suffix naming")
            if len(text.split()) < 4 and not re.search(r"[A-Z]", text):
                score -= 1.2
                issues.append("too vague to differentiate")
            if re.search(r"\d+", text) or any(k in lower for k in ("zero", "only", "fail", "never", "proof", "sketch")):
                score += 1.2

            s = _clamp(score)
            verdict = "PASS" if s >= 8.0 else ("CONDITIONAL" if s >= 6.0 else "KILL")
            reason = (
                "Killed for " + "; ".join(issues)
                if issues
                else "Concrete specificity and differentiated angle survive scrutiny."
            )
            results.append(
                {
                    "index": int(idx_str),
                    "name": text[:80],
                    "score": s,
                    "verdict": verdict,
                    "strongest_asset": "Specific concrete framing" if s >= 7.5 else "Minimal baseline",
                    "sharpest_objection": reason,
                    "kill_reason": reason if verdict == "KILL" else "",
                    "required_fixes": [] if verdict == "PASS" else [f"Eliminate {issues[0]}" if issues else "Sharpen concrete proof"],
                }
            )

        results.sort(key=lambda r: r["score"], reverse=True)
        for rank, item in enumerate(results, start=1):
            item["rank"] = rank
        return {"candidates": results}

    def _synthesize_rebuild(self, user_prompt: str) -> dict[str, Any]:
        return {
            "title": "Constraint-Hardened Rebuild Candidate",
            "proposal": (
                "Strip all unverified filler, resolve named P0 safety/UX defects above, "
                "lead with one concrete metric or failing invariant in line 1, and enforce bounded validation before ship."
            ),
            "addressed_defects": [
                "Removed derivative clichés and decorative surface elements",
                "Applied strict edge-case / contrast / atomicity guardrails",
            ],
            "projected_score": 8.4,
        }

    def _synthesize_summary(self, user_prompt: str) -> dict[str, Any]:
        return {
            "executive_diagnosis": "Adjudicated across 10 orthogonal directors with deterministic veto enforcement.",
            "preservation_notes": ["Keep explicit constraints, structured evidence, and verified error bounds intact."],
        }
