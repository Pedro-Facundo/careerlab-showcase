from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from careerlab.domain.models import (
    CandidateProfile,
    Education,
    EligibilityFact,
    EligibilityRequirement,
    EmploymentType,
    EvidenceType,
    EvidenceVerification,
    Experience,
    JobOpportunity,
    Language,
    MatchResult,
    ProfessionalEvidence,
    RolePreference,
    RolePreferenceTier,
    Seniority,
    WorkMode,
)


def _parse_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _parse_datetime(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def _json_ready(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, tuple):
        return [_json_ready(item) for item in value]
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    return value


def _metadata_pairs(value: Any) -> tuple[tuple[str, str], ...]:
    if isinstance(value, dict):
        iterable = value.items()
    else:
        iterable = value or ()
    return tuple((str(key), str(item)) for key, item in iterable)


def to_dict(value: Any) -> dict[str, Any]:
    return _json_ready(asdict(value))


def profile_from_dict(data: dict[str, Any]) -> CandidateProfile:
    return CandidateProfile(
        headline=data["headline"],
        skills=tuple(data.get("skills", ())),
        target_roles=tuple(data.get("target_roles", ())),
        role_preferences=tuple(
            RolePreference(
                role=item["role"],
                tier=RolePreferenceTier(item.get("tier", RolePreferenceTier.PRIMARY.value)),
                rationale=item.get("rationale", ""),
            )
            for item in data.get("role_preferences", ())
        ),
        preferred_locations=tuple(data.get("preferred_locations", ())),
        preferred_work_modes=tuple(WorkMode(item) for item in data.get("preferred_work_modes", ())),
        summary=data.get("summary", ""),
        seniority=Seniority(data.get("seniority", Seniority.UNKNOWN.value)),
        experiences=tuple(
            Experience(
                company=item["company"],
                title=item["title"],
                start_date=_parse_date(item.get("start_date")),
                end_date=_parse_date(item.get("end_date")),
                start_period=item.get("start_period"),
                end_period=item.get("end_period"),
                summary=item.get("summary", ""),
                skills=tuple(item.get("skills", ())),
            )
            for item in data.get("experiences", ())
        ),
        education=tuple(
            Education(
                institution=item["institution"],
                course=item["course"],
                level=item.get("level", ""),
                completed_at=_parse_date(item.get("completed_at")),
                start_period=item.get("start_period"),
                end_period=item.get("end_period"),
            )
            for item in data.get("education", ())
        ),
        languages=tuple(
            Language(name=item["name"], proficiency=item["proficiency"])
            for item in data.get("languages", ())
        ),
        evidence=tuple(
            ProfessionalEvidence(
                title=item["title"],
                evidence_type=EvidenceType(item["evidence_type"]),
                competencies=tuple(item.get("competencies", ())),
                context=item.get("context", ""),
                action=item.get("action", ""),
                outcome=item.get("outcome", ""),
                transferable_to=tuple(item.get("transferable_to", ())),
                verification=EvidenceVerification(
                    item.get("verification", EvidenceVerification.UNVERIFIED.value)
                ),
                source_refs=tuple(item.get("source_refs", ())),
            )
            for item in data.get("evidence", ())
        ),
        industries=tuple(data.get("industries", ())),
        excluded_roles=tuple(data.get("excluded_roles", ())),
        excluded_companies=tuple(data.get("excluded_companies", ())),
        willing_to_travel=data.get("willing_to_travel"),
        metadata=_metadata_pairs(data.get("metadata", ())),
        eligibility_facts=tuple(
            EligibilityFact(
                key=item["key"],
                value=item["value"],
                verification=EvidenceVerification(
                    item.get("verification", EvidenceVerification.UNVERIFIED.value)
                ),
                source_refs=tuple(item.get("source_refs", ())),
            )
            for item in data.get("eligibility_facts", ())
        ),
    )


def job_from_dict(data: dict[str, Any]) -> JobOpportunity:
    return JobOpportunity(
        source=data["source"],
        title=data["title"],
        company=data["company"],
        description=data["description"],
        external_id=data.get("external_id"),
        url=data.get("url"),
        location=data.get("location"),
        work_mode=WorkMode(data.get("work_mode", WorkMode.UNKNOWN.value)),
        required_skills=tuple(data.get("required_skills", ())),
        preferred_skills=tuple(data.get("preferred_skills", ())),
        seniority=Seniority(data.get("seniority", Seniority.UNKNOWN.value)),
        employment_type=EmploymentType(data.get("employment_type", EmploymentType.UNKNOWN.value)),
        required_languages=tuple(data.get("required_languages", ())),
        language_requirements=tuple(
            Language(name=item["name"], proficiency=item.get("proficiency", ""))
            for item in data.get("language_requirements", ())
        ),
        min_years_experience=data.get("min_years_experience"),
        salary_min=data.get("salary_min"),
        salary_max=data.get("salary_max"),
        salary_currency=data.get("salary_currency"),
        published_at=_parse_datetime(data.get("published_at")),
        collected_at=_parse_datetime(data.get("collected_at")) or datetime.now(timezone.utc),
        eligibility_requirements=tuple(
            EligibilityRequirement(
                key=item["key"],
                expected_value=item["expected_value"],
                description=item.get("description", ""),
                remediation_fact_key=item.get("remediation_fact_key"),
                remediation_expected_value=item.get("remediation_expected_value"),
            )
            for item in data.get("eligibility_requirements", ())
        ),
    )


def match_from_dict(data: dict[str, Any]) -> MatchResult:
    return MatchResult(
        total_score=float(data["total_score"]),
        skills_score=float(data["skills_score"]),
        role_score=float(data["role_score"]),
        location_score=float(data["location_score"]),
        work_mode_score=float(data["work_mode_score"]),
        matched_skills=tuple(data.get("matched_skills", ())),
        missing_skills=tuple(data.get("missing_skills", ())),
        reasons=tuple(data.get("reasons", ())),
        algorithm_version=data.get("algorithm_version", "baseline-v0"),
        dimension_scores=tuple((str(name), float(value)) for name, value in data.get("dimension_scores", ())),
        eliminated=bool(data.get("eliminated", False)),
        elimination_reasons=tuple(data.get("elimination_reasons", ())),
    )
