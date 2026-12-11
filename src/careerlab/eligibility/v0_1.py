from __future__ import annotations

import unicodedata

from careerlab.domain.models import (
    CandidateProfile,
    EligibilityCheck,
    EligibilityFact,
    EligibilityRequirement,
    EligibilityResult,
    EligibilityState,
    EvidenceVerification,
    JobOpportunity,
)


ALGORITHM_VERSION = "eligibility-v0.1"

_VERIFIED_STATES = {
    EvidenceVerification.USER_CONFIRMED,
    EvidenceVerification.SOURCE_SUPPORTED,
    EvidenceVerification.OBSERVED,
}


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.strip().casefold())
    return " ".join(
        "".join(char for char in decomposed if not unicodedata.combining(char)).split()
    )


def _index_facts(facts: tuple[EligibilityFact, ...]) -> dict[str, EligibilityFact]:
    indexed: dict[str, EligibilityFact] = {}
    for fact in facts:
        key = _normalize(fact.key)
        if not key:
            raise ValueError("EligibilityFact.key não pode ser vazio.")
        if key in indexed:
            raise ValueError(f"EligibilityFact duplicado para a chave: {fact.key}")
        indexed[key] = fact
    return indexed


def _validate_requirements(requirements: tuple[EligibilityRequirement, ...]) -> None:
    seen: set[str] = set()
    for requirement in requirements:
        key = _normalize(requirement.key)
        if not key:
            raise ValueError("EligibilityRequirement.key não pode ser vazio.")
        if key in seen:
            raise ValueError(
                f"EligibilityRequirement duplicado para a chave: {requirement.key}"
            )
        seen.add(key)


def _evaluate_requirement(
    requirement: EligibilityRequirement,
    facts: dict[str, EligibilityFact],
) -> EligibilityCheck:
    fact = facts.get(_normalize(requirement.key))

    if fact is None:
        return EligibilityCheck(
            key=requirement.key,
            state=EligibilityState.UNKNOWN,
            expected_value=requirement.expected_value,
            reason="Requisito explícito na vaga, mas sem fato correspondente no perfil.",
        )

    if fact.verification not in _VERIFIED_STATES:
        return EligibilityCheck(
            key=requirement.key,
            state=EligibilityState.UNKNOWN,
            expected_value=requirement.expected_value,
            actual_value=fact.value,
            verification=fact.verification,
            reason="Existe um fato correspondente, mas ele ainda não foi confirmado.",
        )

    if _normalize(fact.value) == _normalize(requirement.expected_value):
        return EligibilityCheck(
            key=requirement.key,
            state=EligibilityState.MET,
            expected_value=requirement.expected_value,
            actual_value=fact.value,
            verification=fact.verification,
            reason="Fato confirmado atende exatamente ao requisito estruturado.",
        )

    return EligibilityCheck(
        key=requirement.key,
        state=EligibilityState.UNMET,
        expected_value=requirement.expected_value,
        actual_value=fact.value,
        verification=fact.verification,
        reason="Fato confirmado não atende ao valor exigido pela vaga.",
    )


def evaluate_eligibility(
    profile: CandidateProfile,
    job: JobOpportunity,
) -> EligibilityResult:
    """Avalia apenas requisitos explícitos de elegibilidade.

    O eixo é deliberadamente categórico. Ele não altera o matching-v1.2,
    não infere requisitos a partir do texto livre e não converte UNKNOWN em MET.
    """

    requirements = job.eligibility_requirements
    _validate_requirements(requirements)

    if not requirements:
        return EligibilityResult(
            overall_state=EligibilityState.UNKNOWN,
            checks=(),
            algorithm_version=ALGORITHM_VERSION,
        )

    facts = _index_facts(profile.eligibility_facts)
    checks = tuple(_evaluate_requirement(requirement, facts) for requirement in requirements)

    if any(check.state is EligibilityState.UNMET for check in checks):
        overall = EligibilityState.UNMET
    elif any(check.state is EligibilityState.UNKNOWN for check in checks):
        overall = EligibilityState.UNKNOWN
    else:
        overall = EligibilityState.MET

    return EligibilityResult(
        overall_state=overall,
        checks=checks,
        algorithm_version=ALGORITHM_VERSION,
    )
