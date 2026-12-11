from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from careerlab.domain.models import (
    CandidateProfile,
    EvidenceType,
    EvidenceVerification,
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


ALGORITHM_VERSION = "transition-v0.1"

VERIFICATION_FACTORS = {
    EvidenceVerification.OBSERVED: 1.00,
    EvidenceVerification.SOURCE_SUPPORTED: 0.95,
    EvidenceVerification.USER_CONFIRMED: 0.85,
    EvidenceVerification.UNVERIFIED: 0.00,
}

EVIDENCE_TYPE_FACTORS = {
    EvidenceType.WORK_EXPERIENCE: 1.00,
    EvidenceType.WORK_PROJECT: 0.90,
    EvidenceType.CERTIFICATION: 0.80,
    EvidenceType.EDUCATION: 0.75,
    EvidenceType.PERSONAL_PROJECT: 0.55,
    EvidenceType.OTHER: 0.50,
}

DIRECTION_SCORES = {
    RolePreferenceTier.PRIMARY: 100.0,
    RolePreferenceTier.ADJACENT: 85.0,
    RolePreferenceTier.DEVELOPMENT: 65.0,
    RolePreferenceTier.FALLBACK: 20.0,
}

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

ROLE_COMPATIBILITY_THRESHOLD = 0.60


@dataclass(frozen=True, slots=True)
class _CompetencySignal:
    normalized: str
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


def _token_similarity(left: str, right: str) -> float:
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def _role_compatibility(left: str, right: str) -> float:
    left_normalized = _normalize_role_title(left)
    right_normalized = _normalize_role_title(right)
    if not left_normalized or not right_normalized:
        return 0.0
    if left_normalized == right_normalized:
        return 1.0
    similarity = _token_similarity(left_normalized, right_normalized)
    return similarity if similarity >= ROLE_COMPATIBILITY_THRESHOLD else 0.0


def _evidence_strength(evidence: ProfessionalEvidence) -> float:
    return round(
        VERIFICATION_FACTORS[evidence.verification]
        * EVIDENCE_TYPE_FACTORS[evidence.evidence_type],
        4,
    )


def _admissible_evidence(
    profile: CandidateProfile,
) -> tuple[tuple[tuple[int, ProfessionalEvidence, float], ...], tuple[TransitionIgnoredEvidence, ...]]:
    admitted: list[tuple[int, ProfessionalEvidence, float]] = []
    ignored: list[TransitionIgnoredEvidence] = []

    for index, evidence in enumerate(profile.evidence):
        strength = _evidence_strength(evidence)
        if evidence.verification is EvidenceVerification.UNVERIFIED:
            ignored.append(
                TransitionIgnoredEvidence(
                    title=evidence.title,
                    reason="unverified",
                )
            )
            continue
        if not evidence.competencies:
            ignored.append(
                TransitionIgnoredEvidence(
                    title=evidence.title,
                    reason="no_competencies",
                )
            )
            continue
        admitted.append((index, evidence, strength))

    return tuple(admitted), tuple(ignored)


def _best_competency_signals(
    admitted: tuple[tuple[int, ProfessionalEvidence, float], ...],
) -> dict[str, _CompetencySignal]:
    best: dict[str, _CompetencySignal] = {}
    for index, evidence, strength in admitted:
        for competency in evidence.competencies:
            normalized = normalize_text(competency)
            if not normalized:
                continue
            current = best.get(normalized)
            signal = _CompetencySignal(
                normalized=normalized,
                competency=competency,
                evidence_index=index,
                strength=strength,
            )
            if current is None or signal.strength > current.strength:
                best[normalized] = signal
    return best


def _skill_bridge(
    job: JobOpportunity,
    signals: dict[str, _CompetencySignal],
) -> tuple[float, tuple[str, ...], tuple[str, ...], set[int]]:
    required: dict[str, str] = {}
    preferred: dict[str, str] = {}

    for skill in job.required_skills:
        normalized = normalize_text(skill)
        if normalized:
            required.setdefault(normalized, skill)

    for skill in job.preferred_skills:
        normalized = normalize_text(skill)
        if normalized and normalized not in required:
            preferred.setdefault(normalized, skill)

    denominator = len(required) * 2 + len(preferred)
    if denominator == 0:
        return 0.0, (), (), set()

    numerator = 0.0
    matched: list[str] = []
    used_evidence: set[int] = set()

    for normalized, original in required.items():
        signal = signals.get(normalized)
        if signal is None:
            continue
        numerator += 2 * signal.strength
        matched.append(original)
        used_evidence.add(signal.evidence_index)

    for normalized, original in preferred.items():
        signal = signals.get(normalized)
        if signal is None:
            continue
        numerator += signal.strength
        matched.append(original)
        used_evidence.add(signal.evidence_index)

    unmatched_required = tuple(
        original
        for normalized, original in required.items()
        if normalized not in signals
    )

    score = round(numerator / denominator * 100, 2)
    return score, tuple(matched), unmatched_required, used_evidence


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
    best_score = 0.0
    best_tier: RolePreferenceTier | None = None

    matching_preferences = []
    for preference in profile.role_preferences:
        compatibility = _role_compatibility(preference.role, job.title)
        if compatibility <= 0:
            continue
        score = DIRECTION_SCORES[preference.tier] * compatibility
        matching_preferences.append((score, preference.tier))

    if matching_preferences:
        best_score, best_tier = max(matching_preferences, key=lambda item: item[0])
        return round(best_score, 2), best_tier, True

    matching_targets = [
        _role_compatibility(role, job.title)
        for role in profile.target_roles
    ]
    matching_targets = [value for value in matching_targets if value > 0]
    if matching_targets:
        return round(max(matching_targets) * 100, 2), RolePreferenceTier.PRIMARY, True

    return 0.0, None, False


def _language_state(
    profile: CandidateProfile,
    job: JobOpportunity,
) -> tuple[bool, tuple[str, ...]]:
    if not job.language_requirements:
        return False, ()

    profile_languages = {
        normalize_text(language.name): normalize_text(language.proficiency)
        for language in profile.languages
    }

    clearly_unmet = False
    constraints: list[str] = []

    for requirement in job.language_requirements:
        language_name = normalize_text(requirement.name)
        required_level = normalize_text(requirement.proficiency)
        actual_level = profile_languages.get(language_name)

        if actual_level is None:
            clearly_unmet = True
            constraints.append(
                f"language_requirement_unmet:{requirement.name}:{requirement.proficiency}"
            )
            continue

        required_rank = PROFICIENCY_RANK.get(required_level)
        actual_rank = PROFICIENCY_RANK.get(actual_level)

        if required_rank is None or actual_rank is None:
            constraints.append(
                f"language_requirement_unresolved:{requirement.name}:{requirement.proficiency}"
            )
            continue

        if actual_rank < required_rank:
            clearly_unmet = True
            constraints.append(
                f"language_requirement_unmet:{requirement.name}:{requirement.proficiency}"
            )

    return clearly_unmet, tuple(constraints)


def _raw_band(score: float) -> TransitionBand:
    if score >= 70:
        return TransitionBand.SUPPORTED
    if score >= 45:
        return TransitionBand.REVIEW
    return TransitionBand.WEAK


def _apply_ceiling(current: TransitionBand, ceiling: TransitionBand) -> TransitionBand:
    order = {
        TransitionBand.UNKNOWN: 0,
        TransitionBand.WEAK: 1,
        TransitionBand.REVIEW: 2,
        TransitionBand.SUPPORTED: 3,
    }
    return current if order[current] <= order[ceiling] else ceiling


def evaluate_transition_potential_v0_1(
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
        reasons = (
            "Nenhuma evidência verificada com competências concretas está disponível para este eixo.",
        )
        return TransitionResult(
            score=None,
            band=TransitionBand.UNKNOWN,
            dimension_scores=(),
            unmatched_required_skills=unmatched_required,
            ignored_evidence=ignored,
            unresolved_constraints=tuple(unresolved_constraints),
            reasons=reasons,
            algorithm_version=ALGORITHM_VERSION,
        )

    skill_score, matched, unmatched_required, skill_evidence = _skill_bridge(job, signals)
    role_score, role_targets, role_evidence_index = _role_bridge(job, admitted)
    direction_score, direction_tier, direction_declared = _direction(profile, job)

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

    supporting = []
    for index in sorted(supporting_indices):
        evidence, strength = by_index[index]
        used_competencies = tuple(
            signal.competency
            for signal in signals.values()
            if signal.evidence_index == index
            and normalize_text(signal.competency)
            in {normalize_text(item) for item in matched}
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
        item.evidence_type in {EvidenceType.WORK_EXPERIENCE, EvidenceType.WORK_PROJECT}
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
    strongest_indices = {signal.evidence_index for signal in signals.values()}
    for index, evidence, _ in admitted:
        if index in used_indices:
            continue
        if index not in strongest_indices and any(
            normalize_text(competency) in signals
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
        reasons.append("Tetos aplicados: " + ", ".join(ceiling_reasons))
    if unmatched_required:
        reasons.append(
            "Skills obrigatórias sem ponte explícita: " + ", ".join(unmatched_required)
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
