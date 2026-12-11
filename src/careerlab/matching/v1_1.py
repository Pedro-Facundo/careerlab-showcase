from __future__ import annotations

import re
from dataclasses import dataclass

from careerlab.domain.models import CandidateProfile, JobOpportunity, Language, MatchResult, Seniority, WorkMode
from careerlab.pipeline.fingerprint import normalize_text


ALGORITHM_VERSION = "matching-v1.1"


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


ROLE_TOKEN_ALIASES = {
    "applications": "application",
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
    ("sao", "paulo"),
    ("parana",),
}


BRAZIL_STATE_CODES = {
    "ac", "al", "ap", "am", "ba", "ce", "df", "es", "go", "ma", "mt", "ms", "mg",
    "pa", "pb", "pr", "pe", "pi", "rj", "rn", "rs", "ro", "rr", "sc", "sp", "se", "to",
}


BRAZIL_STATE_NAMES = {
    "acre", "alagoas", "amapa", "amazonas", "bahia", "ceara", "distrito federal",
    "espirito santo", "goias", "maranhao", "mato grosso", "mato grosso do sul",
    "minas gerais", "para", "paraiba", "parana", "pernambuco", "piaui", "rio de janeiro",
    "rio grande do norte", "rio grande do sul", "rondonia", "roraima", "santa catarina",
    "sao paulo", "sergipe", "tocantins",
}


SKILL_ALIAS_GROUPS = (
    frozenset(
        {
            "experiencia laboratorial",
            "rotina laboratorial",
            "laboratory experience",
            "laboratory routine",
        }
    ),
)


PROFICIENCY_RANK = {
    "basico": 1,
    "basic": 1,
    "intermediario": 2,
    "intermediate": 2,
    "avancado": 3,
    "advanced": 3,
    "fluente": 4,
    "fluent": 4,
    "nativo": 5,
    "native": 5,
}


def _exact(value: str, options: tuple[str, ...]) -> bool:
    normalized = normalize_text(value)
    return any(normalized == normalize_text(option) for option in options)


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
    tokens = [ROLE_TOKEN_ALIASES.get(token, token) for token in normalized.split()]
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
    return round(max((_token_similarity(title, role) for role in roles), default=0.0) * 100, 2)


def _same_skill_alias(left: str, right: str) -> bool:
    left_normalized = normalize_text(left)
    right_normalized = normalize_text(right)
    if left_normalized == right_normalized:
        return True
    return any(left_normalized in group and right_normalized in group for group in SKILL_ALIAS_GROUPS)


def _skill_score(
    profile_skills: tuple[str, ...],
    requested: tuple[str, ...],
) -> tuple[float, tuple[str, ...], tuple[str, ...]]:
    if not requested:
        return 50.0, (), ()
    matched = tuple(
        skill
        for skill in requested
        if any(_same_skill_alias(available, skill) for available in profile_skills)
    )
    missing = tuple(skill for skill in requested if skill not in matched)
    return round(len(matched) / len(requested) * 100, 2), matched, missing


def _location_parts(value: str | None) -> tuple[set[str], str | None]:
    normalized = normalize_text(value)
    tokens = set(normalized.split())
    country = None
    if "brasil" in tokens or "brazil" in tokens:
        country = "br"
    elif tokens & BRAZIL_STATE_CODES:
        country = "br"
    else:
        for state in BRAZIL_STATE_NAMES:
            state_tokens = set(state.split())
            if state_tokens.issubset(tokens):
                country = "br"
                break
    return tokens, country


def _location_score(profile: CandidateProfile, job: JobOpportunity) -> float:
    if not profile.preferred_locations or not job.location:
        return 50.0
    if _exact(job.location, profile.preferred_locations):
        return 100.0

    job_tokens, job_country = _location_parts(job.location)
    best = 0.0

    for option in profile.preferred_locations:
        option_tokens, option_country = _location_parts(option)

        if option_country and job_country and option_country == job_country:
            if normalize_text(option) in {"brasil", "brazil"}:
                best = max(best, 100.0)
                continue

            shared_state_code = (option_tokens & job_tokens) & BRAZIL_STATE_CODES
            if shared_state_code:
                best = max(best, 90.0)
                continue

            shared_state_name = False
            for state in BRAZIL_STATE_NAMES:
                state_tokens = set(state.split())
                if state_tokens.issubset(option_tokens) and state_tokens.issubset(job_tokens):
                    shared_state_name = True
                    break
            if shared_state_name:
                best = max(best, 90.0)
            else:
                best = max(best, 70.0)

    return best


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


def _proficiency_rank(value: str) -> int | None:
    normalized_tokens = set(normalize_text(value).split())
    found = [rank for token, rank in PROFICIENCY_RANK.items() if token in normalized_tokens]
    if not found:
        return None
    return min(found)


def _language_by_name(languages: tuple[Language, ...]) -> dict[str, Language]:
    return {normalize_text(language.name): language for language in languages}


def _language_score(profile: CandidateProfile, job: JobOpportunity) -> tuple[float, tuple[str, ...]]:
    available = _language_by_name(profile.languages)

    if job.language_requirements:
        scores: list[float] = []
        missing: list[str] = []

        for requirement in job.language_requirements:
            candidate = available.get(normalize_text(requirement.name))
            if candidate is None:
                scores.append(0.0)
                missing.append(requirement.name)
                continue

            required_rank = _proficiency_rank(requirement.proficiency)
            candidate_rank = _proficiency_rank(candidate.proficiency)

            if required_rank is None or candidate_rank is None:
                scores.append(50.0)
                missing.append(f"{requirement.name} ({requirement.proficiency})")
            elif candidate_rank >= required_rank:
                scores.append(100.0)
            elif candidate_rank == required_rank - 1:
                scores.append(50.0)
                missing.append(f"{requirement.name} ({requirement.proficiency})")
            else:
                scores.append(0.0)
                missing.append(f"{requirement.name} ({requirement.proficiency})")

        return round(sum(scores) / len(scores), 2), tuple(missing)

    if not job.required_languages:
        return 50.0, ()

    missing = tuple(
        language for language in job.required_languages if normalize_text(language) not in available
    )
    matched_count = len(job.required_languages) - len(missing)
    return round(matched_count / len(job.required_languages) * 100, 2), missing


def _elimination_reasons(profile: CandidateProfile, job: JobOpportunity) -> tuple[str, ...]:
    reasons: list[str] = []
    if profile.excluded_companies and _exact(job.company, profile.excluded_companies):
        reasons.append("Empresa está na lista de exclusão do perfil.")
    if profile.excluded_roles and _exact(job.title, profile.excluded_roles):
        reasons.append("Cargo está na lista de exclusão do perfil.")
    return tuple(reasons)


def score_opportunity_v1_1(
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
