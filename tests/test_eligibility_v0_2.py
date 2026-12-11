import pytest

from careerlab.domain.models import (
    CandidateProfile,
    EligibilityFact,
    EligibilityRemediationState,
    EligibilityRequirement,
    EligibilityState,
    EvidenceVerification,
    JobOpportunity,
)
from careerlab.eligibility.v0_1 import evaluate_eligibility as evaluate_v0_1
from careerlab.eligibility.v0_2 import evaluate_eligibility as evaluate_v0_2


def _job(*requirements: EligibilityRequirement) -> JobOpportunity:
    return JobOpportunity(
        source="fixture",
        title="Analista",
        company="Empresa",
        description="Fixture de elegibilidade.",
        eligibility_requirements=tuple(requirements),
    )


def _profile(*facts: EligibilityFact) -> CandidateProfile:
    return CandidateProfile(
        headline="Profissional",
        eligibility_facts=tuple(facts),
    )


def _confirmed(key: str, value: str) -> EligibilityFact:
    return EligibilityFact(
        key=key,
        value=value,
        verification=EvidenceVerification.USER_CONFIRMED,
    )


def _requirement_with_remediation() -> EligibilityRequirement:
    return EligibilityRequirement(
        key="professional_registration",
        expected_value="active",
        remediation_fact_key="professional_registration_reactivation",
        remediation_expected_value="available",
    )


def test_v0_2_sem_requisito_permanece_unknown() -> None:
    result = evaluate_v0_2(_profile(), _job())

    assert result.overall_state is EligibilityState.UNKNOWN
    assert result.checks == ()
    assert result.algorithm_version == "eligibility-v0.2"


def test_unmet_com_remediacao_confirmada_permanece_unmet_e_available() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("professional_registration", "suspended"),
            _confirmed("professional_registration_reactivation", "available"),
        ),
        _job(_requirement_with_remediation()),
    )

    check = result.checks[0]
    assert result.overall_state is EligibilityState.UNMET
    assert check.state is EligibilityState.UNMET
    assert check.remediation_state is EligibilityRemediationState.AVAILABLE
    assert check.remediation_fact_key == "professional_registration_reactivation"
    assert check.remediation_actual_value == "available"
    assert check.remediation_verification is EvidenceVerification.USER_CONFIRMED


def test_remediacao_disponivel_nunca_converte_unmet_em_met() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("professional_registration", "suspended"),
            _confirmed("professional_registration_reactivation", "available"),
        ),
        _job(_requirement_with_remediation()),
    )

    assert result.overall_state is EligibilityState.UNMET
    assert result.checks[0].state is EligibilityState.UNMET


def test_unmet_com_contrato_sem_fato_de_remediacao_resulta_unknown() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("professional_registration", "suspended"),
        ),
        _job(_requirement_with_remediation()),
    )

    check = result.checks[0]
    assert check.state is EligibilityState.UNMET
    assert check.remediation_state is EligibilityRemediationState.UNKNOWN
    assert check.remediation_actual_value is None


def test_unmet_com_fato_de_remediacao_nao_verificado_resulta_unknown() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("professional_registration", "suspended"),
            EligibilityFact(
                key="professional_registration_reactivation",
                value="available",
                verification=EvidenceVerification.UNVERIFIED,
            ),
        ),
        _job(_requirement_with_remediation()),
    )

    check = result.checks[0]
    assert check.remediation_state is EligibilityRemediationState.UNKNOWN
    assert check.remediation_verification is EvidenceVerification.UNVERIFIED


def test_unmet_com_remediacao_confirmada_diferente_resulta_unavailable() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("professional_registration", "suspended"),
            _confirmed("professional_registration_reactivation", "unavailable"),
        ),
        _job(_requirement_with_remediation()),
    )

    check = result.checks[0]
    assert check.state is EligibilityState.UNMET
    assert check.remediation_state is EligibilityRemediationState.UNAVAILABLE


def test_unmet_sem_contrato_de_remediacao_fica_not_applicable() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("required_residency", "Cidade A"),
        ),
        _job(
            EligibilityRequirement(
                key="required_residency",
                expected_value="Cidade B",
            )
        ),
    )

    check = result.checks[0]
    assert check.state is EligibilityState.UNMET
    assert check.remediation_state is EligibilityRemediationState.NOT_APPLICABLE


def test_met_nao_avalia_remediacao() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("professional_registration", "active"),
            _confirmed("professional_registration_reactivation", "available"),
        ),
        _job(_requirement_with_remediation()),
    )

    check = result.checks[0]
    assert check.state is EligibilityState.MET
    assert check.remediation_state is EligibilityRemediationState.NOT_APPLICABLE


def test_unknown_nao_avalia_remediacao() -> None:
    result = evaluate_v0_2(
        _profile(
            _confirmed("professional_registration_reactivation", "available"),
        ),
        _job(_requirement_with_remediation()),
    )

    check = result.checks[0]
    assert check.state is EligibilityState.UNKNOWN
    assert check.remediation_state is EligibilityRemediationState.NOT_APPLICABLE


def test_contrato_de_remediacao_incompleto_e_rejeitado() -> None:
    with pytest.raises(ValueError, match="Contrato de remediação"):
        evaluate_v0_2(
            _profile(
                _confirmed("professional_registration", "suspended"),
            ),
            _job(
                EligibilityRequirement(
                    key="professional_registration",
                    expected_value="active",
                    remediation_fact_key="professional_registration_reactivation",
                )
            ),
        )


def test_v0_1_permanece_sem_semantica_de_remediacao() -> None:
    result = evaluate_v0_1(
        _profile(
            _confirmed("professional_registration", "suspended"),
            _confirmed("professional_registration_reactivation", "available"),
        ),
        _job(_requirement_with_remediation()),
    )

    check = result.checks[0]
    assert result.algorithm_version == "eligibility-v0.1"
    assert result.overall_state is EligibilityState.UNMET
    assert check.state is EligibilityState.UNMET
    assert check.remediation_state is EligibilityRemediationState.NOT_APPLICABLE
