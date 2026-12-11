from careerlab.domain.models import CandidateProfile, JobOpportunity
from careerlab.matching.ranking import rank_opportunities


def test_ranking_coloca_melhor_aderencia_primeiro() -> None:
    profile = CandidateProfile(
        headline="Gerente de Contas",
        skills=("vendas B2B", "CRM"),
        target_roles=("Gerente de Contas",),
    )
    strong = JobOpportunity(
        source="fixture",
        title="Gerente de Contas",
        company="Empresa A",
        description="Descrição",
        required_skills=("vendas B2B", "CRM"),
    )
    weak = JobOpportunity(
        source="fixture",
        title="Engenheiro de Software",
        company="Empresa B",
        description="Descrição",
        required_skills=("Python", "Kubernetes"),
    )

    ranked = rank_opportunities(profile, [("weak", weak), ("strong", strong)])

    assert ranked[0].fingerprint == "strong"
    assert ranked[0].match.total_score > ranked[1].match.total_score
    assert ranked[0].match.algorithm_version == "matching-v1.2"
    assert ranked[1].match.algorithm_version == "matching-v1.2"
