from careerlab.domain.models import JobOpportunity
from careerlab.pipeline.ingestion import ingest_opportunities
from careerlab.storage.sqlite import SQLiteOpportunityRepository


def test_ingestao_reporta_repeticoes_sem_duplicar_storage(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()
    job = JobOpportunity(
        source="fixture",
        external_id="same-job",
        title="Cargo",
        company="Empresa",
        description="Descrição",
    )

    report = ingest_opportunities(repository, [job, job])

    assert report.received == 2
    assert report.unique == 1
    assert len(report.fingerprints) == 1
    assert len(repository.list_opportunities()) == 1
