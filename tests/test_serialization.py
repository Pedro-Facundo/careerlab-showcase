from careerlab.domain.models import (
    CandidateProfile,
    EligibilityFact,
    EligibilityRequirement,
    EvidenceVerification,
    JobOpportunity,
    Seniority,
    WorkMode,
)
from careerlab.io.serialization import job_from_dict, profile_from_dict, to_dict


def test_profile_round_trip_preserva_campos() -> None:
    profile = CandidateProfile(
        headline="Gerente de Contas",
        skills=("vendas B2B", "IVD"),
        target_roles=("Key Account Manager",),
        preferred_work_modes=(WorkMode.HYBRID,),
        seniority=Seniority.MANAGER,
        metadata=(("fixture", "true"),),
        eligibility_facts=(
            EligibilityFact(
                key="professional_registration",
                value="active",
                verification=EvidenceVerification.USER_CONFIRMED,
                source_refs=("fixture:user",),
            ),
        ),
    )
    restored = profile_from_dict(to_dict(profile))
    assert restored == profile


def test_job_round_trip_preserva_identidade() -> None:
    job = JobOpportunity(
        source="fixture",
        external_id="123",
        title="Key Account Manager",
        company="Empresa",
        description="Descrição",
        work_mode=WorkMode.REMOTE,
        required_skills=("vendas B2B",),
        eligibility_requirements=(
            EligibilityRequirement(
                key="professional_registration",
                expected_value="active",
                description="Registro profissional ativo.",
                remediation_fact_key="professional_registration_reactivation",
                remediation_expected_value="available",
            ),
        ),
    )
    restored = job_from_dict(to_dict(job))
    assert restored == job


def test_job_legacy_sem_remediacao_continua_compativel() -> None:
    restored = job_from_dict(
        {
            "source": "fixture",
            "title": "Analista",
            "company": "Empresa",
            "description": "Descrição",
            "eligibility_requirements": [
                {
                    "key": "drivers_license_b",
                    "expected_value": "yes",
                }
            ],
        }
    )

    requirement = restored.eligibility_requirements[0]
    assert requirement.remediation_fact_key is None
    assert requirement.remediation_expected_value is None
