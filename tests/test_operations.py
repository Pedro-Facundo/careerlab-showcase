from __future__ import annotations

import os
import stat
from pathlib import Path

from careerlab.domain.models import CandidateProfile, JobOpportunity
from careerlab.operations import backup_database, database_health, restore_database, run_smoke
from careerlab.storage.sqlite import SCHEMA_VERSION, SQLiteOpportunityRepository


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_health_valida_schema_e_integridade(tmp_path: Path) -> None:
    database = tmp_path / "careerlab.db"
    repository = SQLiteOpportunityRepository(database)
    repository.initialize()

    health = database_health(database)

    assert health["healthy"] is True
    assert health["schema_version"] == SCHEMA_VERSION
    assert health["quick_check"] == "ok"
    assert set(health["counts"]) == {
        "axis_results",
        "match_results",
        "opportunities",
        "opportunity_decisions",
        "opportunity_versions",
        "profile_versions",
    }
    if os.name == "posix":
        assert _mode(database) == 0o600


def test_backup_e_restore_sao_consistentes(tmp_path: Path) -> None:
    database = tmp_path / "careerlab.db"
    repository = SQLiteOpportunityRepository(database)
    repository.initialize()
    repository.store_profile(CandidateProfile(headline="Perfil sintético"))

    backup = tmp_path / "backup" / "careerlab.sqlite"
    backup_database(database, backup)

    if os.name == "posix":
        assert _mode(backup) == 0o600

    job = JobOpportunity(
        source="fixture",
        external_id="after-backup",
        title="Cargo",
        company="Empresa",
        description="Criada depois do backup",
    )
    fingerprint = repository.upsert_opportunity(job)
    assert repository.get_opportunity(fingerprint) == job

    restored, safety = restore_database(backup, database, tmp_path / "safety")
    restored_repository = SQLiteOpportunityRepository(restored)

    assert safety is not None
    assert safety.exists()
    assert restored_repository.get_latest_profile() == CandidateProfile(headline="Perfil sintético")
    assert restored_repository.get_opportunity(fingerprint) is None
    assert database_health(restored)["healthy"] is True

    if os.name == "posix":
        assert _mode(restored) == 0o600
        assert _mode(safety) == 0o600


def test_smoke_operacional_nao_depende_de_rede() -> None:
    result = run_smoke()

    assert result["ok"] is True
    assert result["network_used"] is False
    assert result["algorithm_version"] == "matching-v1.2"
    assert result["schema_version"] == SCHEMA_VERSION
