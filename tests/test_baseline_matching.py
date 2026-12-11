from careerlab.domain.models import CandidateProfile, JobOpportunity, WorkMode
from careerlab.matching.baseline import score_opportunity


def test_matching_prioriza_vaga_aderente() -> None:
    profile = CandidateProfile(
        headline="Gerente de Contas em diagnóstico laboratorial",
        skills=("IVD", "vendas B2B", "key account management", "licitações"),
        target_roles=("Key Account Manager", "Gerente de Contas"),
        preferred_locations=("Bauru, SP",),
        preferred_work_modes=(WorkMode.HYBRID, WorkMode.REMOTE),
    )

    job = JobOpportunity(
        source="fixture",
        title="Key Account Manager",
        company="Empresa Exemplo",
        description="Atuação comercial no segmento de diagnóstico.",
        location="Bauru, SP",
        work_mode=WorkMode.HYBRID,
        required_skills=("IVD", "vendas B2B", "key account management"),
    )

    result = score_opportunity(profile, job)

    assert result.total_score == 100.0
    assert result.missing_skills == ()
    assert result.algorithm_version == "baseline-v0"


def test_matching_expoe_gaps_sem_inventar_aderencia() -> None:
    profile = CandidateProfile(
        headline="Gerente de Contas",
        skills=("vendas B2B",),
        target_roles=("Gerente de Contas",),
    )

    job = JobOpportunity(
        source="fixture",
        title="Gerente de Contas",
        company="Empresa Exemplo",
        description="Vaga de exemplo",
        required_skills=("vendas B2B", "inglês avançado", "Salesforce"),
    )

    result = score_opportunity(profile, job)

    assert result.skills_score == 33.33
    assert result.matched_skills == ("vendas B2B",)
    assert result.missing_skills == ("inglês avançado", "Salesforce")
    assert result.total_score < 100


def test_score_sem_preferencias_desconhecidas_permanece_neutro() -> None:
    profile = CandidateProfile(headline="Profissional")
    job = JobOpportunity(
        source="fixture",
        title="Cargo qualquer",
        company="Empresa",
        description="Descrição",
    )

    result = score_opportunity(profile, job)

    assert result.skills_score == 50.0
    assert result.role_score == 50.0
    assert result.location_score == 50.0
    assert result.work_mode_score == 50.0
    assert result.total_score == 50.0
