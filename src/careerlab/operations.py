from __future__ import annotations

import os
import platform
import sqlite3
import tempfile
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from careerlab.domain.models import (
    CandidateProfile,
    JobOpportunity,
    OpportunityDecision,
    OpportunityStatus,
    Seniority,
    WorkMode,
)
from careerlab.matching.v1 import recommendation_band
from careerlab.matching.v1_2 import score_opportunity_v1_2
from careerlab.storage.sqlite import SCHEMA_VERSION, SQLiteOpportunityRepository


EXPECTED_TABLES = {
    "profile_versions",
    "opportunities",
    "opportunity_decisions",
    "match_results",
    "opportunity_versions",
    "axis_results",
}


def _secure_file(path: Path) -> None:
    if os.name == "posix":
        os.chmod(path, 0o600)


def package_version() -> str:
    try:
        return version("careerlab")
    except PackageNotFoundError:
        return "source"


def database_health(database_path: str | Path) -> dict[str, object]:
    path = Path(database_path)
    parent = path.parent
    result: dict[str, object] = {
        "healthy": False,
        "package_version": package_version(),
        "release_sha": os.getenv("CAREERLAB_RELEASE_SHA"),
        "python_version": platform.python_version(),
        "architecture": platform.machine(),
        "database_path": str(path),
        "database_exists": path.exists(),
        "parent_exists": parent.exists(),
        "parent_writable": parent.exists() and os.access(parent, os.W_OK),
        "schema_version": None,
        "expected_schema_version": SCHEMA_VERSION,
        "quick_check": None,
        "tables": [],
        "counts": {},
        "errors": [],
    }

    if not path.exists():
        result["errors"] = ["database_missing"]
        return result

    try:
        connection = sqlite3.connect(path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        try:
            quick_check = str(connection.execute("PRAGMA quick_check").fetchone()[0])
            schema_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                ).fetchall()
            }
            counts = {
                table: int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                for table in sorted(EXPECTED_TABLES & tables)
            }
        finally:
            connection.close()
    except sqlite3.Error as exc:
        result["errors"] = [f"sqlite_error:{exc.__class__.__name__}"]
        return result

    errors: list[str] = []
    if quick_check != "ok":
        errors.append("quick_check_failed")
    if schema_version != SCHEMA_VERSION:
        errors.append("schema_version_mismatch")
    missing_tables = sorted(EXPECTED_TABLES - tables)
    if missing_tables:
        errors.append("missing_tables:" + ",".join(missing_tables))
    if not result["parent_writable"]:
        errors.append("database_parent_not_writable")

    result.update(
        {
            "healthy": not errors,
            "schema_version": schema_version,
            "quick_check": quick_check,
            "tables": sorted(tables),
            "counts": counts,
            "errors": errors,
        }
    )
    return result


def _validate_sqlite_file(path: Path) -> None:
    if not path.is_file():
        raise FileNotFoundError(path)
    connection = sqlite3.connect(path, timeout=5.0)
    try:
        check = str(connection.execute("PRAGMA quick_check").fetchone()[0])
    finally:
        connection.close()
    if check != "ok":
        raise RuntimeError(f"Backup SQLite inválido: quick_check={check}")


def _sqlite_sidecars(path: Path) -> tuple[Path, Path]:
    return Path(str(path) + "-wal"), Path(str(path) + "-shm")


def _remove_sqlite_sidecars(path: Path) -> None:
    for sidecar in _sqlite_sidecars(path):
        sidecar.unlink(missing_ok=True)


def _assert_restore_window(database_path: Path) -> None:
    if not database_path.exists():
        return
    connection = sqlite3.connect(database_path, timeout=1.0)
    try:
        connection.execute("BEGIN EXCLUSIVE")
        connection.rollback()
    except sqlite3.OperationalError as exc:
        raise RuntimeError(
            "Banco está em uso; interrompa writers antes de restaurar."
        ) from exc
    finally:
        connection.close()


def backup_database(database_path: str | Path, output_path: str | Path) -> Path:
    source_path = Path(database_path)
    output = Path(output_path)
    if not source_path.is_file():
        raise FileNotFoundError(source_path)

    output.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output.with_name(output.name + ".tmp")
    temp_output.unlink(missing_ok=True)

    source = sqlite3.connect(source_path, timeout=5.0)
    destination = sqlite3.connect(temp_output)
    _secure_file(temp_output)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()

    _validate_sqlite_file(temp_output)
    os.replace(temp_output, output)
    _secure_file(output)
    return output


def restore_database(
    backup_path: str | Path,
    database_path: str | Path,
    safety_backup_dir: str | Path | None = None,
) -> tuple[Path, Path | None]:
    backup = Path(backup_path)
    target = Path(database_path)
    _validate_sqlite_file(backup)
    target.parent.mkdir(parents=True, exist_ok=True)
    _assert_restore_window(target)

    safety_backup: Path | None = None
    if target.exists():
        directory = Path(safety_backup_dir) if safety_backup_dir else target.parent / "pre-restore"
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        safety_backup = directory / f"careerlab-pre-restore-{timestamp}.sqlite"
        backup_database(target, safety_backup)

    temp_target = target.with_name(target.name + ".restore.tmp")
    temp_target.unlink(missing_ok=True)
    source = sqlite3.connect(backup, timeout=5.0)
    destination = sqlite3.connect(temp_target)
    _secure_file(temp_target)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()

    _validate_sqlite_file(temp_target)

    # WAL/SHM antigos pertencem ao banco substituído e não podem ser reaplicados
    # ao backup restaurado. Restore exige uma janela sem writers ativos.
    _remove_sqlite_sidecars(target)
    os.replace(temp_target, target)
    _secure_file(target)
    _remove_sqlite_sidecars(target)
    _validate_sqlite_file(target)
    return target, safety_backup


def run_smoke() -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="careerlab-smoke-") as workdir:
        database = Path(workdir) / "careerlab-smoke.db"
        repository = SQLiteOpportunityRepository(database)
        repository.initialize()

        profile = CandidateProfile(
            headline="Gerente de Contas em diagnóstico",
            skills=("IVD", "vendas B2B", "key account management"),
            target_roles=("Key Account Manager",),
            preferred_locations=("Bauru, SP",),
            preferred_work_modes=(WorkMode.HYBRID,),
            seniority=Seniority.MANAGER,
        )
        job = JobOpportunity(
            source="smoke",
            external_id="synthetic-1",
            title="Key Account Manager",
            company="Empresa Sintética",
            description="Fixture operacional sem rede.",
            location="Bauru, SP",
            work_mode=WorkMode.HYBRID,
            required_skills=("IVD", "vendas B2B"),
            preferred_skills=("key account management",),
            seniority=Seniority.MANAGER,
        )

        profile_hash = repository.store_profile(profile)
        first_fingerprint = repository.upsert_opportunity(job)
        second_fingerprint = repository.upsert_opportunity(job)
        if first_fingerprint != second_fingerprint:
            raise RuntimeError("Smoke falhou: ingestão deixou de ser idempotente.")

        result = score_opportunity_v1_2(profile, job)
        repository.record_match_result(first_fingerprint, result)
        repository.record_decision(
            OpportunityDecision(
                opportunity_fingerprint=first_fingerprint,
                status=OpportunityStatus.REVIEW,
                reason="smoke sintético",
            )
        )

        persisted_job = repository.get_opportunity(first_fingerprint)
        persisted_match = repository.get_latest_match_result(first_fingerprint)
        health = database_health(database)

        if persisted_job != job:
            raise RuntimeError("Smoke falhou: oportunidade não foi recuperada corretamente.")
        if persisted_match is None or persisted_match.algorithm_version != result.algorithm_version:
            raise RuntimeError("Smoke falhou: MatchResult não foi persistido corretamente.")
        if not health["healthy"]:
            raise RuntimeError(f"Smoke falhou no health do banco: {health['errors']}")

        return {
            "ok": True,
            "profile_hash": profile_hash,
            "fingerprint": first_fingerprint,
            "score": result.total_score,
            "band": recommendation_band(result),
            "algorithm_version": result.algorithm_version,
            "schema_version": health["schema_version"],
            "network_used": False,
        }
