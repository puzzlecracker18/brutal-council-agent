"""Brutal Council: Autonomous 10-Director Adversarial Review & Filtering Engine."""

from brutal_council.calibration import calibrate_verdict, gate_exit_code
from brutal_council.directors import DIRECTORS, DOMAIN_WEIGHTS, get_director
from brutal_council.models import (
    CalibrationReport,
    CandidateEvaluation,
    CouncilConfig,
    CouncilVerdict,
    CrossExamFinding,
    DirectorEvaluation,
    DirectorId,
    DirectorSpec,
    DomainId,
    ExecutionMode,
    ImagePayload,
    ReviewTarget,
    VerdictLabel,
)
from brutal_council.orchestrator import BrutalCouncilAgent

__all__ = [
    "BrutalCouncilAgent",
    "CalibrationReport",
    "CandidateEvaluation",
    "CouncilConfig",
    "CouncilVerdict",
    "CrossExamFinding",
    "DIRECTORS",
    "DOMAIN_WEIGHTS",
    "DirectorEvaluation",
    "DirectorId",
    "DirectorSpec",
    "DomainId",
    "ExecutionMode",
    "ImagePayload",
    "ReviewTarget",
    "VerdictLabel",
    "calibrate_verdict",
    "gate_exit_code",
    "get_director",
]

__version__ = "1.0.0"
