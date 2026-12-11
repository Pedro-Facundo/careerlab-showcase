from __future__ import annotations

import re
import unicodedata

from careerlab.domain.models import CandidateProfile, JobOpportunity, MatchResult, WorkMode


WEIGHTS = {
    "skills": 0.50,
    "role": 0.25,
    "location": 0.15,
    "work_mode": 0.10,
}


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.lower().strip()
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def _exact_normalized_match(value: str, options: tuple[str, ...]) -> bool:
    normalized = _normalize(value)
    return any(normalized == _normalize(option) for option in options)


def _token_similarity(value: str, option: str) -> float:
    left = set(_normalize(value).split())
    right = set(_normalize(option).split())
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _role_score(title: str, target_roles: tuple[str, ...]) -> float:
    if not target_roles:
        return 50.0
    if _exact_normalized_match(title, target_roles):
        return 100.0
    return round(max((_token_similarity(title, role) for role in target_roles), default=0.0) * 100, 2)


def _skills_score(profile: CandidateProfile, job: JobOpportunity) -> tuple[float, tuple[str, ...], tuple[str, ...]]:
    if not job.required_skills:
        return 50.0, (), ()

    profile_skills = {_normalize(skill): skill for skill in profile.skills}
    matched: list[str] = []
    missing: list[str] = []

    for required in job.required_skills:
        if _normalize(required) in profile_skills:
            matched.append(required)
        else:
            missing.append(required)

    score = len(matched) / len(job.required_skills) * 100
    return round(score, 2), tuple(matched), tuple(missing)


def _location_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.preferred_locations or not job.location:
        return 50.0
    return 100.0 if _exact_normalized_match(job.location, profile.preferred_locations) else 0.0


def _work_mode_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.preferred_work_modes or job.work_mode is WorkMode.UNKNOWN:
        return 50.0
    return 100.0 if job.work_mode in profile.preferred_work_modes else 0.0


def score_opportunity(profile: CandidateProfile, job: JobOpportunity) -> MatchResult:
    skills_score, matched, missing = _skills_score(profile, job)
    role_score = _role_score(job.title, profile.target_roles)
    location_score = _location_score(profile, job)
    work_mode_score = _work_mode_score(profile, job)

    total = round(
        skills_score * WEIGHTS["skills"]
        + role_score * WEIGHTS["role"]
        + location_score * WEIGHTS["location"]
        + work_mode_score * WEIGHTS["work_mode"],
        2,
    )

    reasons = (
        f"Competências: {skills_score:.0f}/100",
        f"Cargo: {role_score:.0f}/100",
        f"Localização: {location_score:.0f}/100",
        f"Modalidade: {work_mode_score:.0f}/100",
    )

    return MatchResult(
        total_score=total,
        skills_score=skills_score,
        role_score=role_score,
        location_score=location_score,
        work_mode_score=work_mode_score,
        matched_skills=matched,
        missing_skills=missing,
        reasons=reasons,
    )
