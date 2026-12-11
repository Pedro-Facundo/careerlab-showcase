from careerlab.domain.models import CandidateProfile, JobOpportunity, Language, Seniority, WorkMode
from careerlab.matching.v1 import recommendation_band, score_opportunity_v1


def test_v1_prioriza_vaga_com_aderencia_multidimensional() -> None:
    profile = CandidateProfile(
        headline="Gerente de Contas",
        skills=("vendas B2B", "key account management", "CRM", "negociação"),
        target_roles=("Key Account Manager",),
        preferred_locations=("Bauru, SP",),
        preferred_work_modes=(WorkMode.HYBRID,),
        seniority=Seniority.MANAGER,
        languages=(Language(name="Português", proficiency="nativo"),),
    )
    job = JobOpportunity(
        source="fixture",
        title="Key Account Manager",
        company="Empresa",
        description="Descrição",
        location="Bauru, SP",
        work_mode=WorkMode.HYBRID,
        seniority=Seniority.MANAGER,
        required_skills=("vendas B2B", "key account management", "negociação"),
        preferred_skills=("CRM",),
        required_languages=("Português",),
    )

    result = score_opportunity_v1(profile, job)

    assert result.total_score == 100.0
    assert result.algorithm_version == "matching-v1.0"
    assert result.eliminated is False
    assert recommendation_band(result) == "excellent"


def test_v1_expoe_gap_sem_transformar_em_eliminatorio() -> None:
    profile = CandidateProfile(
        headline="Gerente de Contas",
        skills=("vendas B2B",),
        target_roles=("Key Account Manager",),
    )
    job = JobOpportunity(
        source="fixture",
        title="Key Account Manager",
        company="Empresa",
        description="Descrição",
        required_skills=("vendas B2B", "Salesforce"),
    )

    result = score_opportunity_v1(profile, job)

    assert "Salesforce" in result.missing_skills
    assert result.eliminated is False
    assert 0 < result.total_score < 100


def test_v1_respeita_exclusao_explicita_de_empresa() -> None:
    profile = CandidateProfile(
        headline="Profissional",
        excluded_companies=("Empresa Bloqueada",),
    )
    job = JobOpportunity(
        source="fixture",
        title="Cargo",
        company="Empresa Bloqueada",
        description="Descrição",
    )

    result = score_opportunity_v1(profile, job)

    assert result.eliminated is True
    assert result.total_score == 0.0
    assert result.elimination_reasons
    assert recommendation_band(result) == "eliminated"
