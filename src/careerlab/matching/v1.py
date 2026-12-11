from __future__ import annotations

from dataclasses import dataclass

from careerlab.domain.models import CandidateProfile, JobOpportunity, MatchResult, Seniority, WorkMode
from careerlab.pipeline.fingerprint import normalize_text


ALGORITHM_VERSION = "matching-v1.0"


@dataclass(frozen=True, slots=True)
class MatchingWeights:
    required_skills: float = 0.30
    preferred_skills: float = 0.10
    role: float = 0.20
    location: float = 0.10
    work_mode: float = 0.10
    seniority: float = 0.10
    languages: float = 0.10

    def __post_init__(self) -> None:
        total = sum(
            (
                self.required_skills,
                self.preferred_skills,
                self.role,
                self.location,
                self.work_mode,
                self.seniority,
                self.languages,
            )
        )
        if abs(total - 1.0) > 1e-9:
            raise ValueError("Os pesos do matching devem somar 1.0")


DEFAULT_WEIGHTS = MatchingWeights()


SENIORITY_RANK = {
    Seniority.INTERN: 0,
    Seniority.JUNIOR: 1,
    Seniority.MID: 2,
    Seniority.SENIOR: 3,
    Seniority.SPECIALIST: 4,
    Seniority.LEAD: 5,
    Seniority.MANAGER: 6,
    Seniority.DIRECTOR: 7,
    Seniority.EXECUTIVE: 8,
}


def _exact(value: str, options: tuple[str, ...]) -> bool:
    normalized = normalize_text(value)
    return any(normalized == normalize_text(option) for option in options)


def _token_similarity(value: str, option: str) -> float:
    left = set(normalize_text(value).split())
    right = set(normalize_text(option).split())
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _role_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.target_roles:
        return 50.0
    if _exact(job.title, profile.target_roles):
        return 100.0
    return round(max((_token_similarity(job.title, role) for role in profile.target_roles), default=0.0) * 100, 2)


def _skill_score(profile_skills: tuple[str, ...], requested: tuple[str, ...]) -> tuple[float, tuple[str, ...], tuple[str, ...]]:
    if not requested:
        return 50.0, (), ()
    available = {normalize_text(skill) for skill in profile_skills}
    matched = tuple(skill for skill in requested if normalize_text(skill) in available)
    missing = tuple(skill for skill in requested if normalize_text(skill) not in available)
    return round(len(matched) / len(requested) * 100, 2), matched, missing


def _location_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.preferred_locations or not job.location:
        return 50.0
    return 100.0 if _exact(job.location, profile.preferred_locations) else 0.0


def _work_mode_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.preferred_work_modes or job.work_mode is WorkMode.UNKNOWN:
        return 50.0
    return 100.0 if job.work_mode in profile.preferred_work_modes else 0.0


def _seniority_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if profile.seniority is Seniority.UNKNOWN or job.seniority is Seniority.UNKNOWN:
        return 50.0
    difference = SENIORITY_RANK[profile.seniority] - SENIORITY_RANK[job.seniority]
    if difference == 0:
        return 100.0
    if difference == 1:
        return 90.0
    if difference == -1:
        return 75.0
    if abs(difference) == 2:
        return 60.0
    return 35.0


def _language_score(profile: CandidateProfile, job: JobOpportunity) -> tuple[float, tuple[str, ...]]:
    if not job.required_languages:
        return 50.0, ()
    available = {normalize_text(language.name) for language in profile.languages}
    missing = tuple(language for language in job.required_languages if normalize_text(language) not in available)
    matched_count = len(job.required_languages) - len(missing)
    return round(matched_count / len(job.required_languages) * 100, 2), missing


def _elimination_reasons(profile: CandidateProfile, job: JobOpportunity) -> tuple[str, ...]:
    reasons: list[str] = []
    if profile.excluded_companies and _exact(job.company, profile.excluded_companies):
        reasons.append("Empresa está na lista de exclusão do perfil.")
    if profile.excluded_roles and _exact(job.title, profile.excluded_roles):
        reasons.append("Cargo está na lista de exclusão do perfil.")
    return tuple(reasons)


def score_opportunity_v1(
    profile: CandidateProfile,
    job: JobOpportunity,
    weights: MatchingWeights = DEFAULT_WEIGHTS,
) -> MatchResult:
    required_score, matched_required, missing_required = _skill_score(profile.skills, job.required_skills)
    preferred_score, matched_preferred, missing_preferred = _skill_score(profile.skills, job.preferred_skills)
    role_score = _role_score(profile, job)
    location_score = _location_score(profile, job)
    work_mode_score = _work_mode_score(profile, job)
    seniority_score = _seniority_score(profile, job)
    language_score, missing_languages = _language_score(profile, job)

    total = round(
        required_score * weights.required_skills
        + preferred_score * weights.preferred_skills
        + role_score * weights.role
        + location_score * weights.location
        + work_mode_score * weights.work_mode
        + seniority_score * weights.seniority
        + language_score * weights.languages,
        2,
    )

    elimination_reasons = _elimination_reasons(profile, job)
    eliminated = bool(elimination_reasons)
    if eliminated:
        total = 0.0

    matched = tuple(dict.fromkeys((*matched_required, *matched_preferred)))
    missing = tuple(dict.fromkeys((*missing_required, *missing_preferred)))

    reasons = [
        f"Competências obrigatórias: {required_score:.0f}/100",
        f"Competências desejáveis: {preferred_score:.0f}/100",
        f"Cargo: {role_score:.0f}/100",
        f"Localização: {location_score:.0f}/100",
        f"Modalidade: {work_mode_score:.0f}/100",
        f"Senioridade: {seniority_score:.0f}/100",
        f"Idiomas: {language_score:.0f}/100",
    ]
    if missing_languages:
        reasons.append("Idiomas não encontrados no perfil: " + ", ".join(missing_languages))

    return MatchResult(
        total_score=total,
        skills_score=round(required_score * 0.75 + preferred_score * 0.25, 2),
        role_score=role_score,
        location_score=location_score,
        work_mode_score=work_mode_score,
        matched_skills=matched,
        missing_skills=missing,
        reasons=tuple(reasons),
        algorithm_version=ALGORITHM_VERSION,
        dimension_scores=(
            ("required_skills", required_score),
            ("preferred_skills", preferred_score),
            ("role", role_score),
            ("location", location_score),
            ("work_mode", work_mode_score),
            ("seniority", seniority_score),
            ("languages", language_score),
        ),
        eliminated=eliminated,
        elimination_reasons=elimination_reasons,
    )


def recommendation_band(result: MatchResult) -> str:
    if result.eliminated:
        return "eliminated"
    if result.total_score >= 85:
        return "excellent"
    if result.total_score >= 70:
        return "strong"
    if result.total_score >= 55:
        return "review"
    return "low"
