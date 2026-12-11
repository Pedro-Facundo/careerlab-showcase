from __future__ import annotations

import re
from dataclasses import dataclass

from careerlab.domain.models import (
    CandidateProfile,
    EvidenceType,
    JobOpportunity,
    ProfessionalEvidence,
    RolePreferenceTier,
)
from careerlab.pipeline.fingerprint import normalize_text
from careerlab.transition.models import (
    TransitionBand,
    TransitionIgnoredEvidence,
    TransitionResult,
    TransitionSupportingEvidence,
)
from careerlab.transition.v0_1 import (
    DIRECTION_SCORES,
    _admissible_evidence,
    _apply_ceiling,
    _language_state,
    _raw_band,
)


ALGORITHM_VERSION = "transition-v0.2"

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
    "biomedico": "biomedical",
    "biomedica": "biomedical",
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

ROLE_COMPATIBILITY_THRESHOLD = 0.60

COMMERCIAL_MARKERS = (
    "sales",
    "vendas",
    "comercial",
    "commercial",
    "pre sales",
    "presales",
    "pre venda",
    "pre vendas",
)

COMPETENCY_ALIAS_GROUPS = {
    "problem_solving": frozenset(
        {
            "troubleshooting",
            "problem solving",
            "solucao de problemas",
            "resolucao de problemas",
        }
    ),
    "client_training": frozenset(
        {
            "client training",
            "customer training",
            "user training",
            "treinamento de clientes",
            "treinamento de usuarios",
        }
    ),
    "customer_relationship": frozenset(
        {
            "client relationship",
            "customer relationship",
            "customer relations",
            "relacionamento com clientes",
            "interface com clientes",
            "relacionamento b2b",
        }
    ),
    "clinical_laboratory": frozenset(
        {
            "laboratory experience",
            "laboratory routine",
            "clinical laboratory",
            "clinical laboratory experience",
            "experiencia laboratorial",
            "rotina laboratorial",
            "laboratorio clinico",
            "laboratorio de analises clinicas",
        }
    ),
    "technical_support": frozenset(
        {
            "technical support",
            "suporte tecnico",
        }
    ),
    "application_support": frozenset(
        {
            "application support",
            "applications support",
            "suporte de aplicacoes",
            "suporte de aplicacao",
        }
    ),
}


@dataclass(frozen=True, slots=True)
class _CompetencySignal:
    canonical: str
    competency: str
    evidence_index: int
    strength: float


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
    tokens: list[str] = []

    for token in normalized.split():
        token = ROLE_TOKEN_ALIASES.get(token, token)
        if token not in ROLE_STOPWORDS:
            tokens.append(token)

    tokens = _strip_known_geo_suffix(tokens)
    if tokens and tokens[-1] in ROLE_LEVEL_SUFFIXES:
        tokens = tokens[:-1]
    tokens = _strip_known_geo_suffix(tokens)
    return " ".join(tokens)


def _role_variants(value: str) -> tuple[str, ...]:
    candidates = [value]

    parts = re.split(r"\s+\|\s+|\s+-\s+", value or "", maxsplit=1)
    if len(parts) == 2 and parts[0].strip():
        candidates.append(parts[0].strip())

    variants: list[str] = []
    for candidate in candidates:
        normalized = _normalize_role_title(candidate)
        if normalized and normalized not in variants:
            variants.append(normalized)

    return tuple(variants)


def _commercial_marker_present(value: str) -> bool:
    normalized = normalize_text(value)
    if not normalized:
        return False

    padded = f" {normalized} "
    return any(f" {marker} " in padded for marker in COMMERCIAL_MARKERS)


def _token_similarity(left: str, right: str) -> float:
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def _role_compatibility(left: str, right: str) -> float:
    if _commercial_marker_present(left) != _commercial_marker_present(right):
        return 0.0

    best = 0.0
    for left_variant in _role_variants(left):
        for right_variant in _role_variants(right):
            if left_variant == right_variant:
                return 1.0
            similarity = _token_similarity(left_variant, right_variant)
            if similarity >= ROLE_COMPATIBILITY_THRESHOLD:
                best = max(best, similarity)

    return best


def _competency_key(value: str) -> str:
    normalized = normalize_text(value)
    if not normalized:
        return ""

    for canonical, aliases in COMPETENCY_ALIAS_GROUPS.items():
        if normalized in aliases:
            return canonical

    return normalized


def _best_competency_signals(
    admitted: tuple[tuple[int, ProfessionalEvidence, float], ...],
) -> dict[str, _CompetencySignal]:
    best: dict[str, _CompetencySignal] = {}

    for index, evidence, strength in admitted:
        for competency in evidence.competencies:
            canonical = _competency_key(competency)
            if not canonical:
                continue

            signal = _CompetencySignal(
                canonical=canonical,
                competency=competency,
                evidence_index=index,
                strength=strength,
            )
            current = best.get(canonical)

            if current is None or signal.strength > current.strength:
                best[canonical] = signal

    return best


def _job_skills(
    values: tuple[str, ...],
    *,
    excluded: set[str] | None = None,
) -> dict[str, str]:
    excluded = excluded or set()
    result: dict[str, str] = {}

    for value in values:
        canonical = _competency_key(value)
        if canonical and canonical not in excluded:
            result.setdefault(canonical, value)

    return result


def _skill_bridge(
    job: JobOpportunity,
    signals: dict[str, _CompetencySignal],
) -> tuple[
    float,
    tuple[str, ...],
    tuple[str, ...],
    set[int],
    set[str],
]:
    required = _job_skills(job.required_skills)
    preferred = _job_skills(
        job.preferred_skills,
        excluded=set(required),
    )

    denominator = len(required) * 2 + len(preferred)
    if denominator == 0:
        return 0.0, (), (), set(), set()

    numerator = 0.0
    matched: list[str] = []
    matched_keys: set[str] = set()
    used_evidence: set[int] = set()

    for canonical, original in required.items():
        signal = signals.get(canonical)
        if signal is None:
            continue
        numerator += 2 * signal.strength
        matched.append(original)
        matched_keys.add(canonical)
        used_evidence.add(signal.evidence_index)

    for canonical, original in preferred.items():
        signal = signals.get(canonical)
        if signal is None:
            continue
        numerator += signal.strength
        matched.append(original)
        matched_keys.add(canonical)
        used_evidence.add(signal.evidence_index)

    unmatched_required = tuple(
        original
        for canonical, original in required.items()
        if canonical not in signals
    )

    score = round(numerator / denominator * 100, 2)
    return (
        score,
        tuple(matched),
        unmatched_required,
        used_evidence,
        matched_keys,
    )


def _role_bridge(
    job: JobOpportunity,
    admitted: tuple[tuple[int, ProfessionalEvidence, float], ...],
) -> tuple[float, tuple[str, ...], int | None]:
    best_score = 0.0
    best_targets: tuple[str, ...] = ()
    best_evidence_index: int | None = None

    for index, evidence, strength in admitted:
        compatible: list[tuple[str, float]] = []

        for target in evidence.transferable_to:
            compatibility = _role_compatibility(target, job.title)
            if compatibility > 0:
                compatible.append((target, compatibility))

        if not compatible:
            continue

        max_compatibility = max(value for _, value in compatible)
        score = round(max_compatibility * strength * 100, 2)

        if score > best_score:
            best_score = score
            best_targets = tuple(
                target
                for target, value in compatible
                if value == max_compatibility
            )
            best_evidence_index = index

    return best_score, best_targets, best_evidence_index


def _direction(
    profile: CandidateProfile,
    job: JobOpportunity,
) -> tuple[float, RolePreferenceTier | None, bool]:
    matching_preferences = []

    for preference in profile.role_preferences:
        compatibility = _role_compatibility(preference.role, job.title)
        if compatibility <= 0:
            continue

        score = DIRECTION_SCORES[preference.tier] * compatibility
        matching_preferences.append((score, preference.tier))

    if matching_preferences:
        best_score, best_tier = max(
            matching_preferences,
            key=lambda item: item[0],
        )
        return round(best_score, 2), best_tier, True

    matching_targets = [
        _role_compatibility(role, job.title)
        for role in profile.target_roles
    ]
    matching_targets = [value for value in matching_targets if value > 0]

    if matching_targets:
        return (
            round(max(matching_targets) * 100, 2),
            RolePreferenceTier.PRIMARY,
            True,
        )

    return 0.0, None, False


def evaluate_transition_potential_v0_2(
    profile: CandidateProfile,
    job: JobOpportunity,
) -> TransitionResult:
    admitted, ignored = _admissible_evidence(profile)
    signals = _best_competency_signals(admitted)

    unmatched_required = tuple(job.required_skills)
    language_unmet, language_constraints = _language_state(profile, job)

    unresolved_constraints = list(language_constraints)
    if job.min_years_experience is not None and job.min_years_experience > 0:
        unresolved_constraints.append(
            f"min_years_experience:{job.min_years_experience:g}"
        )

    if not admitted:
        return TransitionResult(
            score=None,
            band=TransitionBand.UNKNOWN,
            dimension_scores=(),
            unmatched_required_skills=unmatched_required,
            ignored_evidence=ignored,
            unresolved_constraints=tuple(unresolved_constraints),
            reasons=(
                "Nenhuma evidência verificada com competências concretas está disponível para este eixo.",
            ),
            algorithm_version=ALGORITHM_VERSION,
        )

    (
        skill_score,
        matched,
        unmatched_required,
        skill_evidence,
        matched_keys,
    ) = _skill_bridge(job, signals)

    role_score, role_targets, role_evidence_index = _role_bridge(
        job,
        admitted,
    )
    direction_score, direction_tier, direction_declared = _direction(
        profile,
        job,
    )

    score = round(
        skill_score * 0.55
        + role_score * 0.30
        + direction_score * 0.15,
        2,
    )

    band = _raw_band(score)
    ceiling_reasons: list[str] = []

    supporting_indices = set(skill_evidence)
    if role_evidence_index is not None:
        supporting_indices.add(role_evidence_index)

    by_index = {
        index: (evidence, strength)
        for index, evidence, strength in admitted
    }

    supporting: list[TransitionSupportingEvidence] = []

    for index in sorted(supporting_indices):
        evidence, strength = by_index[index]

        used_competencies = tuple(
            signal.competency
            for signal in signals.values()
            if signal.evidence_index == index
            and signal.canonical in matched_keys
        )

        used_targets = tuple(
            target
            for target in evidence.transferable_to
            if _role_compatibility(target, job.title) > 0
        )

        supporting.append(
            TransitionSupportingEvidence(
                title=evidence.title,
                evidence_type=evidence.evidence_type,
                verification=evidence.verification,
                competencies=used_competencies,
                transfer_targets=used_targets,
                strength=strength,
            )
        )

    if supporting and all(
        item.evidence_type is EvidenceType.PERSONAL_PROJECT
        for item in supporting
    ):
        ceiling_reasons.append("personal_project_only")
        band = _apply_ceiling(band, TransitionBand.REVIEW)

    has_structured_skills = bool(job.required_skills or job.preferred_skills)
    if has_structured_skills and not matched:
        ceiling_reasons.append("no_structured_skill_bridge")
        band = _apply_ceiling(band, TransitionBand.WEAK)

    if not direction_declared:
        ceiling_reasons.append("outside_declared_direction")
        band = _apply_ceiling(band, TransitionBand.REVIEW)

    formal_support = any(
        item.evidence_type in {
            EvidenceType.WORK_EXPERIENCE,
            EvidenceType.WORK_PROJECT,
        }
        for item in supporting
    )

    if (
        job.min_years_experience is not None
        and job.min_years_experience > 0
        and not formal_support
    ):
        ceiling_reasons.append("formal_experience_not_supported")
        band = _apply_ceiling(band, TransitionBand.REVIEW)

    if language_unmet:
        ceiling_reasons.append("language_requirement_unmet")
        band = _apply_ceiling(band, TransitionBand.REVIEW)

    used_indices = set(supporting_indices)
    duplicate_ignored: list[TransitionIgnoredEvidence] = []
    strongest_indices = {
        signal.evidence_index
        for signal in signals.values()
    }

    for index, evidence, _ in admitted:
        if index in used_indices:
            continue

        if index not in strongest_indices and any(
            _competency_key(competency) in signals
            for competency in evidence.competencies
        ):
            duplicate_ignored.append(
                TransitionIgnoredEvidence(
                    title=evidence.title,
                    reason="weaker_duplicate_competency",
                )
            )

    reasons = [
        f"Skill bridge: {skill_score:.0f}/100",
        f"Role bridge: {role_score:.0f}/100",
        f"Direção declarada: {direction_score:.0f}/100",
    ]

    if ceiling_reasons:
        reasons.append(
            "Tetos aplicados: "
            + ", ".join(ceiling_reasons)
        )

    if unmatched_required:
        reasons.append(
            "Skills obrigatórias sem ponte explícita: "
            + ", ".join(unmatched_required)
        )

    return TransitionResult(
        score=score,
        band=band,
        dimension_scores=(
            ("skill_bridge", skill_score),
            ("role_bridge", role_score),
            ("direction", direction_score),
        ),
        matched_competencies=matched,
        unmatched_required_skills=unmatched_required,
        role_bridge_targets=role_targets,
        direction_tier=direction_tier,
        supporting_evidence=tuple(supporting),
        ignored_evidence=tuple((*ignored, *duplicate_ignored)),
        ceiling_reasons=tuple(dict.fromkeys(ceiling_reasons)),
        unresolved_constraints=tuple(unresolved_constraints),
        reasons=tuple(reasons),
        algorithm_version=ALGORITHM_VERSION,
    )
