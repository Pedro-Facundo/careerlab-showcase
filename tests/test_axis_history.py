from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from careerlab.domain.models import (
    CandidateProfile,
    EligibilityFact,
    EligibilityRequirement,
    EvidenceVerification,
    JobOpportunity,
)
from careerlab.eligibility import evaluate_eligibility_v0_2
from careerlab.io.serialization import to_dict
from careerlab.operations import database_health
from careerlab.pipeline.fingerprint import opportunity_fingerprint
from careerlab.storage.sqlite import (
    SCHEMA_VERSION,
    SQLiteOpportunityRepository,
    opportunity_payload_hash,
)


V1_SCHEMA = """
CREATE TABLE profile_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_hash TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE opportunities (
    fingerprint TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    external_id TEXT,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

CREATE TABLE opportunity_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_fingerprint TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    decided_at TEXT NOT NULL
);

CREATE TABLE match_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_fingerprint TEXT NOT NULL,
    algorithm_version TEXT NOT NULL,
    total_score REAL NOT NULL,
    payload_json TEXT NOT NULL,
    calculated_at TEXT NOT NULL
);

PRAGMA user_version = 1;
"""


def _legacy_database(database: Path) -> tuple[str, str, JobOpportunity]:
    profile = CandidateProfile(headline="Perfil legado")
    job = JobOpportunity(
        source="fixture",
        external_id="legacy-1",
        title="Application Specialist",
        company="Empresa",
        description="Payload legado preservado.",
    )

    profile_payload = json.dumps(to_dict(profile), ensure_ascii=False, sort_keys=True)
    profile_hash = hashlib.sha256(profile_payload.encode("utf-8")).hexdigest()
    job_payload = json.dumps(to_dict(job), ensure_ascii=False, sort_keys=True)
    fingerprint = opportunity_fingerprint(job)

    with sqlite3.connect(database) as connection:
        connection.executescript(V1_SCHEMA)
        connection.execute(
            """
            INSERT INTO profile_versions (profile_hash, payload_json, created_at)
            VALUES (?, ?, ?)
            """,
            (profile_hash, profile_payload, "2026-09-09T00:00:00+00:00"),
        )
        connection.execute(
            """
            INSERT INTO opportunities (
                fingerprint, source, external_id, title, company,
                payload_json, first_seen_at, last_seen_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fingerprint,
                job.source,
                job.external_id,
                job.title,
                job.company,
                job_payload,
                "2026-09-09T00:00:00+00:00",
                "2026-09-09T00:00:00+00:00",
            ),
        )
        connection.execute(
            """
            INSERT INTO match_results (
                opportunity_fingerprint, algorithm_version, total_score,
                payload_json, calculated_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                fingerprint,
                "matching-v1.2",
                69.0,
                "{}",
                "2026-09-09T00:00:00+00:00",
            ),
        )

    return profile_hash, fingerprint, job


def test_schema_v1_migra_para_v2_sem_alterar_historico(tmp_path: Path) -> None:
    database = tmp_path / "careerlab.db"
    profile_hash, fingerprint, job = _legacy_database(database)

    repository = SQLiteOpportunityRepository(database)
    repository.initialize()

    opportunity_hash, _ = opportunity_payload_hash(job)
    health = database_health(database)

    assert repository.schema_version() == SCHEMA_VERSION == 4
    assert health["healthy"] is True
    assert health["counts"]["profile_versions"] == 1
    assert health["counts"]["opportunities"] == 1
    assert health["counts"]["match_results"] == 1
    assert health["counts"]["opportunity_versions"] == 1
    assert health["counts"]["axis_results"] == 0
    assert repository.get_opportunity_version(fingerprint, opportunity_hash) == job

    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT profile_hash FROM profile_versions"
        ).fetchone()[0] == profile_hash
        assert connection.execute(
            "SELECT algorithm_version FROM match_results"
        ).fetchone()[0] == "matching-v1.2"


def test_upsert_versiona_payload_sem_duplicar_snapshot_identico(tmp_path: Path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()

    job = JobOpportunity(
        source="fixture",
        external_id="version-1",
        title="Analista",
        company="Empresa",
        description="Primeira versão.",
    )

    fingerprint = repository.upsert_opportunity(job)
    repository.upsert_opportunity(job)

    with sqlite3.connect(repository.database_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM opportunity_versions WHERE opportunity_fingerprint = ?",
            (fingerprint,),
        ).fetchone()[0]

    assert count == 1


def test_axis_result_guarda_perfil_e_payload_exato_da_oportunidade(tmp_path: Path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()

    profile = CandidateProfile(
        headline="Biomédico",
        eligibility_facts=(
            EligibilityFact(
                key="professional_registration",
                value="suspended",
                verification=EvidenceVerification.USER_CONFIRMED,
            ),
            EligibilityFact(
                key="professional_registration_reactivation",
                value="available",
                verification=EvidenceVerification.USER_CONFIRMED,
            ),
        ),
    )
    profile_hash = repository.store_profile(profile)

    base_job = JobOpportunity(
        source="fixture",
        external_id="eligibility-1",
        title="Analista de Laboratório",
        company="Empresa",
        description="Vaga de regressão.",
    )
    fingerprint = repository.upsert_opportunity(base_job)

    evaluated_job = replace(
        base_job,
        eligibility_requirements=(
            EligibilityRequirement(
                key="professional_registration",
                expected_value="active",
                remediation_fact_key="professional_registration_reactivation",
                remediation_expected_value="available",
            ),
        ),
    )
    result = evaluate_eligibility_v0_2(profile, evaluated_job)

    stored = repository.record_axis_result(
        axis="eligibility",
        algorithm_version=result.algorithm_version,
        profile_hash=profile_hash,
        opportunity_fingerprint=fingerprint,
        opportunity=evaluated_job,
        payload=to_dict(result),
    )

    assert stored.axis == "eligibility"
    assert stored.algorithm_version == "eligibility-v0.2"
    assert stored.profile_hash == profile_hash
    assert stored.opportunity_fingerprint == fingerprint
    assert repository.get_opportunity_version(fingerprint, stored.opportunity_hash) == evaluated_job
    assert repository.get_latest_axis_result(fingerprint, "eligibility") == stored

    repeated = repository.record_axis_result(
        axis="eligibility",
        algorithm_version=result.algorithm_version,
        profile_hash=profile_hash,
        opportunity_fingerprint=fingerprint,
        opportunity=evaluated_job,
        payload=to_dict(result),
    )

    assert repeated.id == stored.id
    assert repeated.result_hash == stored.result_hash
    assert len(repository.list_axis_results(fingerprint, "eligibility")) == 1


def test_mudanca_de_payload_gera_nova_versao_e_novo_resultado(tmp_path: Path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()

    profile = CandidateProfile(
        headline="Perfil",
        eligibility_facts=(
            EligibilityFact(
                key="license",
                value="no",
                verification=EvidenceVerification.USER_CONFIRMED,
            ),
            EligibilityFact(
                key="license_action",
                value="available",
                verification=EvidenceVerification.USER_CONFIRMED,
            ),
        ),
    )
    profile_hash = repository.store_profile(profile)

    base_job = JobOpportunity(
        source="fixture",
        external_id="eligibility-2",
        title="Cargo",
        company="Empresa",
        description="Mesmo fingerprint por external_id.",
    )
    fingerprint = repository.upsert_opportunity(base_job)

    first_job = replace(
        base_job,
        eligibility_requirements=(
            EligibilityRequirement(
                key="license",
                expected_value="yes",
                remediation_fact_key="license_action",
                remediation_expected_value="available",
            ),
        ),
    )
    first_result = evaluate_eligibility_v0_2(profile, first_job)
    first = repository.record_axis_result(
        axis="eligibility",
        algorithm_version=first_result.algorithm_version,
        profile_hash=profile_hash,
        opportunity_fingerprint=fingerprint,
        opportunity=first_job,
        payload=to_dict(first_result),
    )

    second_job = replace(
        first_job,
        eligibility_requirements=(
            EligibilityRequirement(
                key="license",
                expected_value="yes",
                remediation_fact_key="license_action",
                remediation_expected_value="manual_review",
            ),
        ),
    )
    second_result = evaluate_eligibility_v0_2(profile, second_job)
    second = repository.record_axis_result(
        axis="eligibility",
        algorithm_version=second_result.algorithm_version,
        profile_hash=profile_hash,
        opportunity_fingerprint=fingerprint,
        opportunity=second_job,
        payload=to_dict(second_result),
    )

    assert first.id != second.id
    assert first.opportunity_hash != second.opportunity_hash
    assert first.result_hash != second.result_hash
    assert repository.get_latest_axis_result(fingerprint, "eligibility") == second
    assert [item.id for item in repository.list_axis_results(fingerprint, "eligibility")] == [
        second.id,
        first.id,
    ]


def test_axis_result_rejeita_identidades_nao_auditaveis(tmp_path: Path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()

    profile = CandidateProfile(headline="Perfil")
    profile_hash = repository.store_profile(profile)
    job = JobOpportunity(
        source="fixture",
        external_id="identity-1",
        title="Cargo",
        company="Empresa",
        description="Descrição",
    )
    fingerprint = repository.upsert_opportunity(job)

    with pytest.raises(ValueError, match="profile_hash"):
        repository.record_axis_result(
            axis="eligibility",
            algorithm_version="eligibility-v0.2",
            profile_hash="hash-inexistente",
            opportunity_fingerprint=fingerprint,
            opportunity=job,
            payload={"overall_state": "unknown"},
        )

    with pytest.raises(ValueError, match="fingerprint"):
        repository.record_axis_result(
            axis="eligibility",
            algorithm_version="eligibility-v0.2",
            profile_hash=profile_hash,
            opportunity_fingerprint="fingerprint-incorreto",
            opportunity=job,
            payload={"overall_state": "unknown"},
        )
