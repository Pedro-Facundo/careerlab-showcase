from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from careerlab.domain.models import EvidenceType, EvidenceVerification, RolePreferenceTier


class TransitionBand(str, Enum):
    SUPPORTED = "supported"
    REVIEW = "review"
    WEAK = "weak"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class TransitionSupportingEvidence:
    title: str
    evidence_type: EvidenceType
    verification: EvidenceVerification
    competencies: tuple[str, ...] = ()
    transfer_targets: tuple[str, ...] = ()
    strength: float = 0.0


@dataclass(frozen=True, slots=True)
class TransitionIgnoredEvidence:
    title: str
    reason: str


@dataclass(frozen=True, slots=True)
class TransitionResult:
    score: float | None
    band: TransitionBand
    dimension_scores: tuple[tuple[str, float], ...] = ()
    matched_competencies: tuple[str, ...] = ()
    unmatched_required_skills: tuple[str, ...] = ()
    role_bridge_targets: tuple[str, ...] = ()
    direction_tier: RolePreferenceTier | None = None
    supporting_evidence: tuple[TransitionSupportingEvidence, ...] = ()
    ignored_evidence: tuple[TransitionIgnoredEvidence, ...] = ()
    ceiling_reasons: tuple[str, ...] = ()
    unresolved_constraints: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()
    algorithm_version: str = "transition-v0.1"

    def __post_init__(self) -> None:
        if self.score is not None and not 0 <= self.score <= 100:
            raise ValueError("Transition score deve estar entre 0 e 100.")
        if any(not 0 <= value <= 100 for _, value in self.dimension_scores):
            raise ValueError("Scores de dimensão devem estar entre 0 e 100.")
        if self.band is TransitionBand.UNKNOWN and self.score is not None:
            raise ValueError("Transition band unknown exige score nulo.")
