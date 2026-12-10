"""Strict Pydantic v2 data models for Brutal Council orchestration."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ExecutionMode = Literal["FILTER", "AUDIT", "GATE", "PREMORTEM", "REBUILD"]

DomainId = Literal[
    "general",
    "software_architecture",
    "code_pr",
    "ui_ux",
    "product_strategy",
    "writing_docs",
    "growth_hooks",
    "video_media",
    "career_decisions",
    "ai_prompts",
]

VerdictLabel = Literal["PASS", "CONDITIONAL", "KILL"]

DirectorId = Literal[
    "hook_attention",
    "design_minimalist",
    "originality",
    "clarity_compression",
    "technical_realist",
    "distribution_adoption",
    "longevity",
    "skeptical_outsider",
    "human_voice",
    "devils_advocate",
]


class DirectorSpec(BaseModel):
    """Charter and adversarial criteria for one of the 10 Directors."""

    index: int = Field(ge=1, le=10)
    id: DirectorId
    name: str
    mandate: str
    signature_question: str
    veto_triggers: list[str]


class ImagePayload(BaseModel):
    """Base64-encoded visual artifact attached to UI/UX or video frame audits."""

    mime_type: str
    base64_data: str
    source_path: str
    width: int | None = None
    height: int | None = None


class ReviewTarget(BaseModel):
    """Normalized artifact or candidate bundle submitted to the Council."""

    title: str
    content: str
    mode: ExecutionMode = "AUDIT"
    domain: DomainId = "general"
    candidates: list[str] = Field(default_factory=list)
    context: str = ""
    source_path: str | None = None
    image: ImagePayload | None = None


class DirectorEvaluation(BaseModel):
    """Structured score and adversarial critique from one Director."""

    director_id: DirectorId
    director_name: str
    score: float = Field(ge=0.0, le=10.0)
    vote: VerdictLabel
    strength: str = ""
    top_objection: str
    evidence_ref: str = ""
    concrete_fix: str = ""
    veto_triggered: bool = False


class CandidateEvaluation(BaseModel):
    """Comparative evaluation entry produced in FILTER / REBUILD modes."""

    rank: int = Field(ge=1)
    name: str
    score: float = Field(ge=0.0, le=10.0)
    verdict: VerdictLabel
    strongest_asset: str
    sharpest_objection: str
    kill_reason: str = ""
    required_fixes: list[str] = Field(default_factory=list)


class CrossExamFinding(BaseModel):
    """Stage 2 adversarial cross-examination & Devil's Advocate challenge."""

    frontrunner_target: str
    devils_advocate_attack: str
    orthogonal_clashes: list[str] = Field(default_factory=list)
    score_adjustment: float = Field(default=0.0, ge=-3.0, le=1.0)
    recommended_escalation: VerdictLabel | None = None


class CalibrationReport(BaseModel):
    """Deterministic mathematical audit enforcing anti-sycophancy bounds."""

    raw_mean: float
    weighted_score: float
    final_score: float
    spread: float
    min_score: float
    max_score: float
    veto_directors: list[str] = Field(default_factory=list)
    slop_warnings: list[str] = Field(default_factory=list)
    inflation_warning: str | None = None
    consensus_index: float = Field(ge=0.0, le=1.0)
    auto_rebuild_triggered: bool = False


class RebuiltCandidate(BaseModel):
    """Fresh high-conviction replacement generated when REBUILD fires."""

    title: str
    proposal: str
    addressed_defects: list[str] = Field(default_factory=list)
    projected_score: float = Field(ge=0.0, le=10.0)


class CouncilVerdict(BaseModel):
    """Final adjudicated deliverable produced by BrutalCouncilAgent."""

    target_title: str
    mode: ExecutionMode
    domain: DomainId
    provider_used: str
    model_used: str
    verdict: VerdictLabel
    overall_score: float = Field(ge=0.0, le=10.0)
    executive_diagnosis: str
    director_evaluations: list[DirectorEvaluation] = Field(default_factory=list)
    candidates: list[CandidateEvaluation] = Field(default_factory=list)
    cross_exam: CrossExamFinding | None = None
    calibration: CalibrationReport
    required_fixes: list[str] = Field(default_factory=list)
    preservation_notes: list[str] = Field(default_factory=list)
    rebuilt_candidate: RebuiltCandidate | None = None
    latency_ms: int = 0


class CouncilConfig(BaseModel):
    """Runtime orchestration configuration for BrutalCouncilAgent."""

    provider: str = "auto"
    model: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    max_concurrency: int = Field(default=5, ge=1, le=10)
    timeout_seconds: float = Field(default=45.0, ge=5.0, le=300.0)
    max_retries: int = Field(default=2, ge=0, le=5)
    auto_rebuild: bool = True
    strict_veto_threshold: float = Field(default=5.0, ge=0.0, le=7.0)
    clustered_panel: bool = False
