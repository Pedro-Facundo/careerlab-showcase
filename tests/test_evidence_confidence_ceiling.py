"""Regra de confiança: projeto pessoal não vira experiência formal e
evidência não verificada nunca conta como fato. Somente dados sintéticos."""

from __future__ import annotations

import pytest

from careerlab.domain.models import (
    CandidateProfile,
    EligibilityFact,
    EligibilityRequirement,
    EligibilityState,
    EvidenceType,
    EvidenceVerification,
    JobOpportunity,
    ProfessionalEvidence,
)
from careerlab.eligibility.v0_2 import evaluate_eligibility
from careerlab.transition import evaluate_transition_potential_v0_2


def _evidence(
    evidence_type: EvidenceType,
    verification: EvidenceVerification,
    title: str = "Evidência sintética",
) -> ProfessionalEvidence:
    return ProfessionalEvidence(
        title=title,
        evidence_type=evidence_type,
        competencies=("python",),
        context="Contexto sintético.",
        action="Ação sintética.",
        outcome="Resultado sintético.",
        transferable_to=("Analista de Dados",),
        verification=verification,
    )


def _profile(*evidence: ProfessionalEvidence) -> CandidateProfile:
    return CandidateProfile(
        headline="Pessoa sintética",
        target_roles=("Analista de Dados",),
        evidence=tuple(evidence),
    )


def _job(min_years: float | None = 3) -> JobOpportunity:
    return JobOpportunity(
        source="fixture",
        title="Analista de Dados",
        company="Empresa Sintética",
        description="Vaga sintética.",
        required_skills=("python",),
        min_years_experience=min_years,
    )


VERIFIED = [
    EvidenceVerification.USER_CONFIRMED,
    EvidenceVerification.SOURCE_SUPPORTED,
    EvidenceVerification.OBSERVED,
]


@pytest.mark.parametrize("verification", VERIFIED)
def test_projeto_pessoal_nao_satisfaz_anos_de_experiencia(verification) -> None:
    result = evaluate_transition_potential_v0_2(
        _profile(_evidence(EvidenceType.PERSONAL_PROJECT, verification)),
        _job(),
    )

    assert "formal_experience_not_supported" in result.ceiling_reasons
    assert "personal_project_only" in result.ceiling_reasons
    assert result.band.value in {"review", "weak", "unknown"}
    assert any(
        c.startswith("min_years_experience") for c in result.unresolved_constraints
    )


@pytest.mark.parametrize("verification", VERIFIED)
def test_projeto_pessoal_junto_de_experiencia_formal_nao_aplica_teto_pessoal(
    verification,
) -> None:
    result = evaluate_transition_potential_v0_2(
        _profile(
            _evidence(EvidenceType.PERSONAL_PROJECT, verification, "Pessoal"),
            _evidence(EvidenceType.WORK_EXPERIENCE, verification, "Formal"),
        ),
        _job(),
    )

    assert "formal_experience_not_supported" not in result.ceiling_reasons


def test_experiencia_formal_verificada_remove_teto_de_anos() -> None:
    result = evaluate_transition_potential_v0_2(
        _profile(
            _evidence(
                EvidenceType.WORK_EXPERIENCE,
                EvidenceVerification.SOURCE_SUPPORTED,
            )
        ),
        _job(),
    )

    assert "formal_experience_not_supported" not in result.ceiling_reasons
    assert "personal_project_only" not in result.ceiling_reasons


@pytest.mark.parametrize(
    "evidence_type",
    [EvidenceType.WORK_EXPERIENCE, EvidenceType.WORK_PROJECT],
)
def test_evidencia_formal_nao_verificada_nao_conta_como_fato(evidence_type) -> None:
    result = evaluate_transition_potential_v0_2(
        _profile(_evidence(evidence_type, EvidenceVerification.UNVERIFIED)),
        _job(),
    )

    assert result.score is None
    assert result.band.value == "unknown"
    assert result.supporting_evidence == ()
    assert [i.reason for i in result.ignored_evidence] == ["unverified"]
    assert any(
        c.startswith("min_years_experience") for c in result.unresolved_constraints
    )


def test_nao_verificada_nao_altera_resultado_de_perfil_verificado() -> None:
    base = _profile(
        _evidence(
            EvidenceType.WORK_EXPERIENCE, EvidenceVerification.OBSERVED, "Ok"
        )
    )
    com_ruido = _profile(
        _evidence(
            EvidenceType.WORK_EXPERIENCE, EvidenceVerification.OBSERVED, "Ok"
        ),
        _evidence(
            EvidenceType.WORK_EXPERIENCE,
            EvidenceVerification.UNVERIFIED,
            "Interpretação",
        ),
    )

    a = evaluate_transition_potential_v0_2(base, _job())
    b = evaluate_transition_potential_v0_2(com_ruido, _job())

    assert a.score == b.score
    assert a.band == b.band
    assert [e.title for e in b.supporting_evidence] == ["Ok"]


def _requirement() -> EligibilityRequirement:
    return EligibilityRequirement(key="formal_years", expected_value="3")


def _eligibility_job() -> JobOpportunity:
    return JobOpportunity(
        source="fixture",
        title="Analista",
        company="Empresa",
        description="Fixture.",
        eligibility_requirements=(_requirement(),),
    )


@pytest.mark.parametrize("value", ["3", "1"])
def test_elegibilidade_fato_nao_verificado_nunca_vira_met_nem_unmet(value) -> None:
    profile = CandidateProfile(
        headline="Pessoa sintética",
        eligibility_facts=(
            EligibilityFact(
                key="formal_years",
                value=value,
                verification=EvidenceVerification.UNVERIFIED,
            ),
        ),
    )

    result = evaluate_eligibility(profile, _eligibility_job())

    assert [c.state for c in result.checks] == [EligibilityState.UNKNOWN]


def test_elegibilidade_projeto_pessoal_nao_satisfaz_requisito_de_anos() -> None:
    profile = _profile(
        _evidence(
            EvidenceType.PERSONAL_PROJECT, EvidenceVerification.OBSERVED
        )
    )

    result = evaluate_eligibility(profile, _eligibility_job())

    assert [c.state for c in result.checks] == [EligibilityState.UNKNOWN]
