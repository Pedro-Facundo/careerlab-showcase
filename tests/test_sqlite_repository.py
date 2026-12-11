from careerlab.domain.models import JobOpportunity, OpportunityDecision, OpportunityStatus
from careerlab.storage.sqlite import SQLiteOpportunityRepository


def test_upsert_da_mesma_vaga_permanece_idempotente(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()
    job = JobOpportunity(
        source="fixture",
        external_id="job-1",
        title="Key Account Manager",
        company="Empresa",
        description="Descrição",
    )

    first = repository.upsert_opportunity(job)
    second = repository.upsert_opportunity(job)

    assert first == second
    assert len(repository.list_opportunities()) == 1
    assert repository.get_opportunity(first) == job


def test_decisao_so_e_registrada_para_vaga_existente(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()
    job = JobOpportunity(
        source="fixture",
        external_id="job-2",
        title="Solutions Consultant",
        company="Empresa",
        description="Descrição",
    )
    fingerprint = repository.upsert_opportunity(job)

    repository.record_decision(
        OpportunityDecision(
            opportunity_fingerprint=fingerprint,
            status=OpportunityStatus.APPROVED,
            reason="Boa aderência",
        )
    )
