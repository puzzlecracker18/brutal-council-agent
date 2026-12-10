"""Registry of the 10 Orthogonal Directors and domain weighting profiles."""

from __future__ import annotations

from brutal_council.models import DirectorId, DirectorSpec, DomainId

DIRECTORS: tuple[DirectorSpec, ...] = (
    DirectorSpec(
        index=1,
        id="hook_attention",
        name="Hook & Attention Director",
        mandate="Evaluate first-impression pull and immediate clarity within the first 2 seconds of cold exposure.",
        signature_question="If an exhausted reader or user sees this cold while busy, why do they pause instead of closing the tab?",
        veto_triggers=[
            "Throat-clearing openers or buried primary value beneath multi-row chrome",
            "Missing focal anchor above the fold or no clear tension/hook",
        ],
    ),
    DirectorSpec(
        index=2,
        id="design_minimalist",
        name="Design & Taste Minimalist",
        mandate="Eliminate visual bloat, AI template slop, amateur hierarchy, and redundant surface noise.",
        signature_question="What element, wrapper, card, or dependency can be deleted immediately without losing function?",
        veto_triggers=[
            "Generic AI SaaS clichés (pastel KPI boxes, pill soup, neon gradients, sparkles icons)",
            "Contrast failures, pixel seams, mobile clipping, or redundant visual duplication",
        ],
    ),
    DirectorSpec(
        index=3,
        id="originality",
        name="Originality Enforcer",
        mandate="Reject derivative defaults, interchangeable phrasing, and cookie-cutter first-generation outputs.",
        signature_question="Could a competitor paste their own name onto this in 10 seconds and have it read identically?",
        veto_triggers=[
            "Buzzword clichés (seamless, game-changing, revolutionary, elevate, empower)",
            "Generic template architecture with zero sharp wedge or distinct craft",
        ],
    ),
    DirectorSpec(
        index=4,
        id="clarity_compression",
        name="Clarity & Compression Editor",
        mandate="Maximize signal-per-word, naming precision, and scannability across screen sizes.",
        signature_question="Can this convey the exact same meaning or behavior in half the words and zero ambiguity?",
        veto_triggers=[
            "Walls of unstructured prose or bloated monolithic functions",
            "Ambiguous CTA labels, duplicated headlines, or truncated identifiers",
        ],
    ),
    DirectorSpec(
        index=5,
        id="technical_realist",
        name="Technical & Domain Realist",
        mandate="Audit correctness, hidden edge cases, invariants, operational cost, and real-world feasibility.",
        signature_question="Does this hold up under messy real inputs, failures, and retries -- or is it fragile hand-waving?",
        veto_triggers=[
            "Race conditions, silent exception swallowing, non-atomic state mutations, SQL/shell injection",
            "Unnecessary heavyweight dependencies where deterministic local logic suffices",
        ],
    ),
    DirectorSpec(
        index=6,
        id="distribution_adoption",
        name="Distribution & Adoption Analyst",
        mandate="Test real human workflow habits, onboarding friction, retention mechanics, and platform realities.",
        signature_question="Will the intended user genuinely use or share this tomorrow without being reminded?",
        veto_triggers=[
            "Vitamin workflows disguised as daily habits or high-friction gated onboarding",
            "Ignoring platform cutoffs (mobile fold, preview truncation, offline constraints)",
        ],
    ),
    DirectorSpec(
        index=7,
        id="longevity",
        name="Longevity & Second-Order Strategist",
        mandate="Project 12-36 months forward to expose maintenance traps, technical debt, and eroding trust.",
        signature_question="Six months after shipping, what breaks, slows the team down, or ages poorly?",
        veto_triggers=[
            "Short-lived novelty gimmicks or tight coupling hiding fragile invariants",
            "Scope creep drifting off the product's core mission",
        ],
    ),
    DirectorSpec(
        index=8,
        id="skeptical_outsider",
        name="Skeptical Outsider",
        mandate="Inspect cold with zero insider context, zero charity, and zero patience for unsupported claims.",
        signature_question="With only 15 seconds and zero backstory, where does a stranger get confused or stop trusting this?",
        veto_triggers=[
            "Undefined acronyms, unexplained codenames, or mismatched UI labels/counts",
            "Bold performance or quality claims lacking concrete proof or scope",
        ],
    ),
    DirectorSpec(
        index=9,
        id="human_voice",
        name="Human Voice & Conviction Critic",
        mandate="Demand earned specificity, authentic builder point of view, and crisp active prose.",
        signature_question="Does this read like a sharp human who cares about the craft, or a committee-scrubbed press release?",
        veto_triggers=[
            "Robotic hedging, synthetic enthusiasm, or stiff bureaucratic voice",
            "Hiding flaws behind diplomatic fluff instead of stating plain tradeoffs",
        ],
    ),
    DirectorSpec(
        index=10,
        id="devils_advocate",
        name="Ruthless Devil's Advocate",
        mandate="Actively attack the consensus favorite, invert core assumptions, and expose fatal single-point failures.",
        signature_question="If this fails catastrophically after launch or merge, what exact overlooked flaw killed it?",
        veto_triggers=[
            "Single points of failure, missing rollback/idempotency, or unmitigated adversarial abuse",
            "Sunk-cost defense of an awkward abstraction or component",
        ],
    ),
)

_DIRECTOR_MAP: dict[DirectorId, DirectorSpec] = {d.id: d for d in DIRECTORS}


def get_director(director_id: DirectorId) -> DirectorSpec:
    """Return the specification for a DirectorId."""
    return _DIRECTOR_MAP[director_id]


# Balanced baseline weights (= 1.0)
_BASE_WEIGHTS: dict[DirectorId, float] = {d.id: 1.0 for d in DIRECTORS}

DOMAIN_WEIGHTS: dict[DomainId, dict[DirectorId, float]] = {
    "general": _BASE_WEIGHTS,
    "software_architecture": {
        **_BASE_WEIGHTS,
        "technical_realist": 1.8,
        "devils_advocate": 1.7,
        "longevity": 1.6,
        "clarity_compression": 1.3,
        "hook_attention": 0.4,
        "distribution_adoption": 0.7,
        "human_voice": 0.5,
    },
    "code_pr": {
        **_BASE_WEIGHTS,
        "technical_realist": 1.9,
        "devils_advocate": 1.7,
        "clarity_compression": 1.4,
        "longevity": 1.4,
        "hook_attention": 0.3,
        "originality": 0.6,
        "distribution_adoption": 0.5,
        "human_voice": 0.4,
    },
    "ui_ux": {
        **_BASE_WEIGHTS,
        "design_minimalist": 1.8,
        "clarity_compression": 1.6,
        "hook_attention": 1.5,
        "skeptical_outsider": 1.4,
        "originality": 1.3,
        "technical_realist": 1.1,
    },
    "product_strategy": {
        **_BASE_WEIGHTS,
        "distribution_adoption": 1.7,
        "devils_advocate": 1.6,
        "skeptical_outsider": 1.5,
        "longevity": 1.4,
        "technical_realist": 1.3,
        "originality": 1.2,
    },
    "writing_docs": {
        **_BASE_WEIGHTS,
        "clarity_compression": 1.7,
        "human_voice": 1.6,
        "skeptical_outsider": 1.5,
        "hook_attention": 1.4,
        "originality": 1.3,
    },
    "growth_hooks": {
        **_BASE_WEIGHTS,
        "hook_attention": 1.9,
        "distribution_adoption": 1.7,
        "originality": 1.6,
        "human_voice": 1.5,
        "clarity_compression": 1.4,
        "technical_realist": 0.6,
    },
    "video_media": {
        **_BASE_WEIGHTS,
        "hook_attention": 1.8,
        "clarity_compression": 1.6,
        "design_minimalist": 1.5,
        "distribution_adoption": 1.4,
        "human_voice": 1.4,
    },
    "career_decisions": {
        **_BASE_WEIGHTS,
        "skeptical_outsider": 1.7,
        "clarity_compression": 1.6,
        "devils_advocate": 1.5,
        "originality": 1.3,
        "longevity": 1.3,
    },
    "ai_prompts": {
        **_BASE_WEIGHTS,
        "technical_realist": 1.7,
        "clarity_compression": 1.6,
        "devils_advocate": 1.6,
        "originality": 1.3,
        "longevity": 1.4,
    },
}

# Orthogonal tension pairs checked during Stage 2 cross-examination
ORTHOGONAL_CONFLICT_PAIRS: tuple[tuple[DirectorId, DirectorId, str], ...] = (
    (
        "hook_attention",
        "design_minimalist",
        "Attention gain conflicts with visual/structural restraint",
    ),
    (
        "originality",
        "technical_realist",
        "Novel concept risks fragility or unnecessary complexity",
    ),
    (
        "distribution_adoption",
        "human_voice",
        "Growth optimization drifted toward robotic bait phrasing",
    ),
    (
        "hook_attention",
        "skeptical_outsider",
        "Bold opener makes promises the substance fails to substantiate",
    ),
)
