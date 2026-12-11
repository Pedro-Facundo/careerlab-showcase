from careerlab.domain.models import CandidateProfile, JobOpportunity
from careerlab.matching.v1 import score_opportunity_v1
from careerlab.storage.sqlite import SQLiteOpportunityRepository


def test_match_result_versionado_pode_ser_recuperado(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()
    profile = CandidateProfile(
        headline="Gerente de Contas",
        skills=("vendas B2B",),
        target_roles=("Gerente de Contas",),
    )
    job = JobOpportunity(
        source="fixture",
        external_id="match-1",
        title="Gerente de Contas",
        company="Empresa",
        description="Descrição",
        required_skills=("vendas B2B",),
    )
    fingerprint = repository.upsert_opportunity(job)
    result = score_opportunity_v1(profile, job)

    repository.record_match_result(fingerprint, result)
    restored = repository.get_latest_match_result(fingerprint)

    assert restored == result
    assert restored.algorithm_version == "matching-v1.0"
