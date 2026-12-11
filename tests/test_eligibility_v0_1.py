import pytest

from careerlab.domain.models import (
    CandidateProfile,
    EligibilityFact,
    EligibilityRequirement,
    EligibilityState,
    EvidenceVerification,
    JobOpportunity,
)
from careerlab.eligibility.v0_1 import evaluate_eligibility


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


def test_sem_requisito_explicito_permanece_unknown() -> None:
    result = evaluate_eligibility(_profile(), _job())

    assert result.overall_state is EligibilityState.UNKNOWN
    assert result.checks == ()
    assert result.algorithm_version == "eligibility-v0.1"


def test_fato_ausente_nao_vira_aprovacao_automatica() -> None:
    result = evaluate_eligibility(
        _profile(),
        _job(
            EligibilityRequirement(
                key="professional_registration",
                expected_value="active",
            )
        ),
    )

    assert result.overall_state is EligibilityState.UNKNOWN
    assert result.checks[0].state is EligibilityState.UNKNOWN
    assert result.checks[0].actual_value is None


def test_fato_nao_verificado_permanece_unknown() -> None:
    result = evaluate_eligibility(
        _profile(
            EligibilityFact(
                key="professional_registration",
                value="active",
                verification=EvidenceVerification.UNVERIFIED,
            )
        ),
        _job(
            EligibilityRequirement(
                key="professional_registration",
                expected_value="active",
            )
        ),
    )

    assert result.overall_state is EligibilityState.UNKNOWN
    assert result.checks[0].state is EligibilityState.UNKNOWN


def test_fato_confirmado_e_equivalente_resulta_met() -> None:
    result = evaluate_eligibility(
        _profile(
            EligibilityFact(
                key="Registro Profissional",
                value="Ativo",
                verification=EvidenceVerification.USER_CONFIRMED,
            )
        ),
        _job(
            EligibilityRequirement(
                key="registro profissional",
                expected_value="ativo",
            )
        ),
    )

    assert result.overall_state is EligibilityState.MET
    assert result.checks[0].state is EligibilityState.MET


def test_fato_confirmado_e_diferente_resulta_unmet() -> None:
    result = evaluate_eligibility(
        _profile(
            EligibilityFact(
                key="required_residency",
                value="Cidade A",
                verification=EvidenceVerification.USER_CONFIRMED,
            )
        ),
        _job(
            EligibilityRequirement(
                key="required_residency",
                expected_value="Cidade B",
            )
        ),
    )

    assert result.overall_state is EligibilityState.UNMET
    assert result.checks[0].state is EligibilityState.UNMET


def test_unmet_domina_unknown_no_estado_geral() -> None:
    result = evaluate_eligibility(
        _profile(
            EligibilityFact(
                key="required_residency",
                value="Cidade A",
                verification=EvidenceVerification.USER_CONFIRMED,
            )
        ),
        _job(
            EligibilityRequirement(
                key="required_residency",
                expected_value="Cidade B",
            ),
            EligibilityRequirement(
                key="professional_registration",
                expected_value="active",
            ),
        ),
    )

    assert result.overall_state is EligibilityState.UNMET
    assert [check.state for check in result.checks] == [
        EligibilityState.UNMET,
        EligibilityState.UNKNOWN,
    ]


def test_todos_requisitos_confirmados_resultam_met() -> None:
    result = evaluate_eligibility(
        _profile(
            EligibilityFact(
                key="professional_registration",
                value="active",
                verification=EvidenceVerification.SOURCE_SUPPORTED,
            ),
            EligibilityFact(
                key="drivers_license",
                value="valid",
                verification=EvidenceVerification.USER_CONFIRMED,
            ),
        ),
        _job(
            EligibilityRequirement(
                key="professional_registration",
                expected_value="active",
            ),
            EligibilityRequirement(
                key="drivers_license",
                expected_value="valid",
            ),
        ),
    )

    assert result.overall_state is EligibilityState.MET
    assert all(check.state is EligibilityState.MET for check in result.checks)


def test_chaves_duplicadas_sao_rejeitadas() -> None:
    with pytest.raises(ValueError, match="duplicado"):
        evaluate_eligibility(
            _profile(
                EligibilityFact(
                    key="CNH",
                    value="valid",
                    verification=EvidenceVerification.USER_CONFIRMED,
                ),
                EligibilityFact(
                    key="cnh",
                    value="valid",
                    verification=EvidenceVerification.USER_CONFIRMED,
                ),
            ),
            _job(
                EligibilityRequirement(
                    key="cnh",
                    expected_value="valid",
                )
            ),
        )
