from __future__ import annotations

import re

from careerlab.domain.models import CandidateProfile, JobOpportunity, MatchResult, WorkMode
from careerlab.matching.v1_1 import (
    DEFAULT_WEIGHTS,
    MatchingWeights,
    _elimination_reasons,
    _language_score,
    _seniority_score,
    _skill_score,
    _work_mode_score,
)
from careerlab.pipeline.fingerprint import normalize_text


ALGORITHM_VERSION = "matching-v1.2"


ROLE_TOKEN_ALIASES = {
    "applications": "application",
    "aplicacao": "application",
    "aplicacoes": "application",
    "especialista": "specialist",
    "analista": "analyst",
    "implantacao": "implementation",
    "implementacao": "implementation",
    "suporte": "support",
    "tecnico": "technical",
    "tecnica": "technical",
}


ROLE_STOPWORDS = {
    "a",
    "as",
    "da",
    "das",
    "de",
    "do",
    "dos",
    "e",
    "em",
    "o",
    "os",
    "para",
}


ROLE_LEVEL_SUFFIXES = {
    "i",
    "ii",
    "iii",
    "iv",
    "jr",
    "junior",
    "pl",
    "pleno",
    "sr",
    "senior",
}


ROLE_GEO_SUFFIXES = {
    ("brasil",),
    ("brazil",),
    ("sp",),
    ("pr",),
    ("sc",),
    ("pe",),
    ("sao", "paulo"),
    ("parana",),
}


BRAZIL_STATE_CODES = {
    "ac", "al", "ap", "am", "ba", "ce", "df", "es", "go", "ma", "mt", "ms", "mg",
    "pa", "pb", "pr", "pe", "pi", "rj", "rn", "rs", "ro", "rr", "sc", "sp", "se", "to",
}


BRAZIL_STATE_NAME_TO_CODE = {
    "acre": "ac",
    "alagoas": "al",
    "amapa": "ap",
    "amazonas": "am",
    "bahia": "ba",
    "ceara": "ce",
    "distrito federal": "df",
    "espirito santo": "es",
    "goias": "go",
    "maranhao": "ma",
    "mato grosso": "mt",
    "mato grosso do sul": "ms",
    "minas gerais": "mg",
    "para": "pa",
    "paraiba": "pb",
    "parana": "pr",
    "pernambuco": "pe",
    "piaui": "pi",
    "rio de janeiro": "rj",
    "rio grande do norte": "rn",
    "rio grande do sul": "rs",
    "rondonia": "ro",
    "roraima": "rr",
    "santa catarina": "sc",
    "sao paulo": "sp",
    "sergipe": "se",
    "tocantins": "to",
}


def _token_similarity(value: str, option: str) -> float:
    left = set(value.split())
    right = set(option.split())
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _strip_known_geo_suffix(tokens: list[str]) -> list[str]:
    changed = True
    while changed and tokens:
        changed = False
        for suffix in sorted(ROLE_GEO_SUFFIXES, key=len, reverse=True):
            length = len(suffix)
            if tuple(tokens[-length:]) == suffix:
                tokens = tokens[:-length]
                changed = True
                break
    return tokens


def _normalize_role_title(value: str) -> str:
    value = re.sub(r"\([A-Z0-9/& -]{2,12}\)", " ", value or "")
    normalized = normalize_text(value)
    tokens = []
    for token in normalized.split():
        token = ROLE_TOKEN_ALIASES.get(token, token)
        if token not in ROLE_STOPWORDS:
            tokens.append(token)

    tokens = _strip_known_geo_suffix(tokens)
    if tokens and tokens[-1] in ROLE_LEVEL_SUFFIXES:
        tokens = tokens[:-1]
    tokens = _strip_known_geo_suffix(tokens)
    return " ".join(tokens)


def _role_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.target_roles:
        return 50.0

    title = _normalize_role_title(job.title)
    roles = tuple(_normalize_role_title(role) for role in profile.target_roles)

    if title in roles:
        return 100.0

    return round(
        max((_token_similarity(title, role) for role in roles), default=0.0) * 100,
        2,
    )


def _state_from_location(normalized: str, tokens: set[str]) -> str | None:
    codes = tokens & BRAZIL_STATE_CODES
    if len(codes) == 1:
        return next(iter(codes))

    for name, code in BRAZIL_STATE_NAME_TO_CODE.items():
        if re.search(rf"(^|\s){re.escape(name)}($|\s)", normalized):
            return code

    return None


def _location_parts(value: str | None) -> tuple[str, set[str], str | None, str | None]:
    normalized = normalize_text(value)
    tokens = set(normalized.split())
    state = _state_from_location(normalized, tokens)

    country = None
    if "brasil" in tokens or "brazil" in tokens or state is not None:
        country = "br"

    return normalized, tokens, country, state


def _same_country_score(work_mode: WorkMode, *, same_state: bool) -> float:
    if work_mode is WorkMode.REMOTE:
        return 100.0

    if same_state:
        if work_mode is WorkMode.HYBRID:
            return 70.0
        if work_mode is WorkMode.ONSITE:
            return 60.0
        return 70.0

    if work_mode is WorkMode.HYBRID:
        return 30.0
    if work_mode is WorkMode.ONSITE:
        return 20.0
    return 40.0


def _broad_country_score(work_mode: WorkMode) -> float:
    if work_mode is WorkMode.REMOTE:
        return 100.0
    if work_mode is WorkMode.HYBRID:
        return 40.0
    if work_mode is WorkMode.ONSITE:
        return 30.0
    return 50.0


def _location_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.preferred_locations or not job.location:
        return 50.0

    job_normalized, _, job_country, job_state = _location_parts(job.location)
    best = 0.0

    for option in profile.preferred_locations:
        option_normalized, _, option_country, option_state = _location_parts(option)

        if job_normalized == option_normalized:
            return 100.0

        if not job_country or not option_country or job_country != option_country:
            continue

        if option_normalized in {"brasil", "brazil"}:
            best = max(best, _broad_country_score(job.work_mode))
            continue

        if option_state and job_state:
            best = max(
                best,
                _same_country_score(
                    job.work_mode,
                    same_state=option_state == job_state,
                ),
            )
            continue

        best = max(best, _broad_country_score(job.work_mode))

    return best


def score_opportunity_v1_2(
    profile: CandidateProfile,
    job: JobOpportunity,
    weights: MatchingWeights = DEFAULT_WEIGHTS,
) -> MatchResult:
    required_score, matched_required, missing_required = _skill_score(
        profile.skills,
        job.required_skills,
    )
    preferred_score, matched_preferred, missing_preferred = _skill_score(
        profile.skills,
        job.preferred_skills,
    )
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
        reasons.append("Idiomas ou níveis não atendidos: " + ", ".join(missing_languages))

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
