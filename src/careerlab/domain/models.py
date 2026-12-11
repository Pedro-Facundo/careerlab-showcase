from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum


class WorkMode(str, Enum):
    ONSITE = "onsite"
    HYBRID = "hybrid"
    REMOTE = "remote"
    UNKNOWN = "unknown"


class Seniority(str, Enum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    SPECIALIST = "specialist"
    LEAD = "lead"
    MANAGER = "manager"
    DIRECTOR = "director"
    EXECUTIVE = "executive"
    UNKNOWN = "unknown"


class EmploymentType(str, Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    TEMPORARY = "temporary"
    INTERNSHIP = "internship"
    OTHER = "other"
    UNKNOWN = "unknown"


class OpportunityStatus(str, Enum):
    NEW = "new"
    RECOMMENDED = "recommended"
    REVIEW = "review"
    APPROVED = "approved"
    IGNORED = "ignored"
    APPLICATION_PREPARED = "application_prepared"
    APPLIED = "applied"
    INTERVIEW = "interview"
    CLOSED = "closed"
    REJECTED = "rejected"
    OFFER = "offer"


class EvidenceType(str, Enum):
    WORK_EXPERIENCE = "work_experience"
    WORK_PROJECT = "work_project"
    PERSONAL_PROJECT = "personal_project"
    EDUCATION = "education"
    CERTIFICATION = "certification"
    OTHER = "other"


class EvidenceVerification(str, Enum):
    UNVERIFIED = "unverified"
    USER_CONFIRMED = "user_confirmed"
    SOURCE_SUPPORTED = "source_supported"
    OBSERVED = "observed"


class RolePreferenceTier(str, Enum):
    PRIMARY = "primary"
    ADJACENT = "adjacent"
    DEVELOPMENT = "development"
    FALLBACK = "fallback"


class EligibilityState(str, Enum):
    MET = "met"
    UNMET = "unmet"
    UNKNOWN = "unknown"


class EligibilityRemediationState(str, Enum):
    NOT_APPLICABLE = "not_applicable"
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Experience:
    company: str
    title: str
    start_date: date | None = None
    end_date: date | None = None
    start_period: str | None = None
    end_period: str | None = None
    summary: str = ""
    skills: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Education:
    institution: str
    course: str
    level: str = ""
    completed_at: date | None = None
    start_period: str | None = None
    end_period: str | None = None


@dataclass(frozen=True, slots=True)
class Language:
    name: str
    proficiency: str


@dataclass(frozen=True, slots=True)
class ProfessionalEvidence:
    title: str
    evidence_type: EvidenceType
    competencies: tuple[str, ...] = ()
    context: str = ""
    action: str = ""
    outcome: str = ""
    transferable_to: tuple[str, ...] = ()
    verification: EvidenceVerification = EvidenceVerification.UNVERIFIED
    source_refs: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RolePreference:
    role: str
    tier: RolePreferenceTier = RolePreferenceTier.PRIMARY
    rationale: str = ""


@dataclass(frozen=True, slots=True)
class EligibilityFact:
    key: str
    value: str
    verification: EvidenceVerification = EvidenceVerification.UNVERIFIED
    source_refs: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EligibilityRequirement:
    key: str
    expected_value: str
    description: str = ""
    remediation_fact_key: str | None = None
    remediation_expected_value: str | None = None


@dataclass(frozen=True, slots=True)
class EligibilityCheck:
    key: str
    state: EligibilityState
    expected_value: str
    actual_value: str | None = None
    verification: EvidenceVerification | None = None
    reason: str = ""
    remediation_state: EligibilityRemediationState = EligibilityRemediationState.NOT_APPLICABLE
    remediation_fact_key: str | None = None
    remediation_actual_value: str | None = None
    remediation_verification: EvidenceVerification | None = None
    remediation_reason: str = ""


@dataclass(frozen=True, slots=True)
class EligibilityResult:
    overall_state: EligibilityState
    checks: tuple[EligibilityCheck, ...] = ()
    algorithm_version: str = "eligibility-v0.1"


@dataclass(frozen=True, slots=True)
class CandidateProfile:
    headline: str
    skills: tuple[str, ...] = ()
    target_roles: tuple[str, ...] = ()
    role_preferences: tuple[RolePreference, ...] = ()
    preferred_locations: tuple[str, ...] = ()
    preferred_work_modes: tuple[WorkMode, ...] = ()
    summary: str = ""
    seniority: Seniority = Seniority.UNKNOWN
    experiences: tuple[Experience, ...] = ()
    education: tuple[Education, ...] = ()
    languages: tuple[Language, ...] = ()
    evidence: tuple[ProfessionalEvidence, ...] = ()
    industries: tuple[str, ...] = ()
    excluded_roles: tuple[str, ...] = ()
    excluded_companies: tuple[str, ...] = ()
    willing_to_travel: bool | None = None
    metadata: tuple[tuple[str, str], ...] = ()
    eligibility_facts: tuple[EligibilityFact, ...] = ()


@dataclass(frozen=True, slots=True)
class JobOpportunity:
    source: str
    title: str
    company: str
    description: str
    external_id: str | None = None
    url: str | None = None
    location: str | None = None
    work_mode: WorkMode = WorkMode.UNKNOWN
    required_skills: tuple[str, ...] = ()
    preferred_skills: tuple[str, ...] = ()
    seniority: Seniority = Seniority.UNKNOWN
    employment_type: EmploymentType = EmploymentType.UNKNOWN
    required_languages: tuple[str, ...] = ()
    language_requirements: tuple[Language, ...] = ()
    min_years_experience: float | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    published_at: datetime | None = None
    collected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    eligibility_requirements: tuple[EligibilityRequirement, ...] = ()


@dataclass(frozen=True, slots=True)
class MatchResult:
    total_score: float
    skills_score: float
    role_score: float
    location_score: float
    work_mode_score: float
    matched_skills: tuple[str, ...]
    missing_skills: tuple[str, ...]
    reasons: tuple[str, ...]
    algorithm_version: str = "baseline-v0"
    dimension_scores: tuple[tuple[str, float], ...] = ()
    eliminated: bool = False
    elimination_reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        values = [
            self.total_score,
            self.skills_score,
            self.role_score,
            self.location_score,
            self.work_mode_score,
            *(value for _, value in self.dimension_scores),
        ]
        if any(not 0 <= value <= 100 for value in values):
            raise ValueError("Scores devem estar entre 0 e 100.")


@dataclass(frozen=True, slots=True)
class OpportunityDecision:
    opportunity_fingerprint: str
    status: OpportunityStatus
    reason: str = ""
    decided_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
