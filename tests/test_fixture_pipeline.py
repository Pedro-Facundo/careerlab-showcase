import json
from pathlib import Path

from careerlab.domain.models import OpportunityDecision, OpportunityStatus
from careerlab.io.serialization import job_from_dict, profile_from_dict
from careerlab.matching.v1 import score_opportunity_v1
from careerlab.storage.sqlite import SQLiteOpportunityRepository


ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def test_pipeline_local_completo_sem_integracao_externa(tmp_path) -> None:
    profile = profile_from_dict(_load(ROOT / "data/examples/profile.example.json"))
    job = job_from_dict(_load(ROOT / "data/examples/job.example.json"))
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()

    fingerprint = repository.upsert_opportunity(job)
    result = score_opportunity_v1(profile, job)
    repository.record_match_result(fingerprint, result)
    repository.record_decision(
        OpportunityDecision(
            opportunity_fingerprint=fingerprint,
            status=OpportunityStatus.REVIEW,
            reason="Fixture end to end",
        )
    )

    assert repository.get_opportunity(fingerprint) == job
    assert repository.get_latest_match_result(fingerprint) == result
    assert result.algorithm_version == "matching-v1.0"
    assert result.total_score >= 70
