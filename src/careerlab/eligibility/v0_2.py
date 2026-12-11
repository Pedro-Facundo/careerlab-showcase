from __future__ import annotations

from dataclasses import replace
import unicodedata

from careerlab.domain.models import (
    CandidateProfile,
    EligibilityCheck,
    EligibilityFact,
    EligibilityRemediationState,
    EligibilityRequirement,
    EligibilityResult,
    EligibilityState,
    EvidenceVerification,
    JobOpportunity,
)


ALGORITHM_VERSION = "eligibility-v0.2"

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

        remediation_key = requirement.remediation_fact_key
        remediation_value = requirement.remediation_expected_value
        if (remediation_key is None) != (remediation_value is None):
            raise ValueError(
                "Contrato de remediação exige remediation_fact_key e "
                "remediation_expected_value juntos."
            )
        if remediation_key is not None and not _normalize(remediation_key):
            raise ValueError("remediation_fact_key não pode ser vazio.")
        if remediation_value is not None and not _normalize(remediation_value):
            raise ValueError("remediation_expected_value não pode ser vazio.")


def _evaluate_primary(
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


def _evaluate_remediation(
    requirement: EligibilityRequirement,
    facts: dict[str, EligibilityFact],
) -> tuple[
    EligibilityRemediationState,
    str | None,
    str | None,
    EvidenceVerification | None,
    str,
]:
    remediation_key = requirement.remediation_fact_key
    remediation_expected = requirement.remediation_expected_value

    if remediation_key is None or remediation_expected is None:
        return (
            EligibilityRemediationState.NOT_APPLICABLE,
            None,
            None,
            None,
            "Requisito não possui contrato explícito de remediação.",
        )

    fact = facts.get(_normalize(remediation_key))
    if fact is None:
        return (
            EligibilityRemediationState.UNKNOWN,
            remediation_key,
            None,
            None,
            "Há contrato de remediação, mas falta fato correspondente no perfil.",
        )

    if fact.verification not in _VERIFIED_STATES:
        return (
            EligibilityRemediationState.UNKNOWN,
            remediation_key,
            fact.value,
            fact.verification,
            "Existe fato de remediação, mas ele ainda não foi confirmado.",
        )

    if _normalize(fact.value) == _normalize(remediation_expected):
        return (
            EligibilityRemediationState.AVAILABLE,
            remediation_key,
            fact.value,
            fact.verification,
            "Fato confirmado indica remediação disponível para o requisito não atendido.",
        )

    return (
        EligibilityRemediationState.UNAVAILABLE,
        remediation_key,
        fact.value,
        fact.verification,
        "Fato confirmado não atende à condição de remediação estruturada.",
    )


def _evaluate_requirement(
    requirement: EligibilityRequirement,
    facts: dict[str, EligibilityFact],
) -> EligibilityCheck:
    check = _evaluate_primary(requirement, facts)

    if check.state is not EligibilityState.UNMET:
        return check

    (
        remediation_state,
        remediation_fact_key,
        remediation_actual_value,
        remediation_verification,
        remediation_reason,
    ) = _evaluate_remediation(requirement, facts)

    return replace(
        check,
        remediation_state=remediation_state,
        remediation_fact_key=remediation_fact_key,
        remediation_actual_value=remediation_actual_value,
        remediation_verification=remediation_verification,
        remediation_reason=remediation_reason,
    )


def evaluate_eligibility(
    profile: CandidateProfile,
    job: JobOpportunity,
) -> EligibilityResult:
    """Avalia elegibilidade atual e remediação explícita sem misturar os estados.

    O estado principal continua sendo met/unmet/unknown. A remediação só é
    avaliada para requisitos atualmente unmet e nunca converte unmet em met.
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
