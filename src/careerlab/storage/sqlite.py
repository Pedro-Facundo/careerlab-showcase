from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from careerlab.domain.models import CandidateProfile, JobOpportunity, MatchResult, OpportunityDecision
from careerlab.io.serialization import job_from_dict, match_from_dict, profile_from_dict, to_dict
from careerlab.pipeline.duplicates import DUPLICADA, compare_opportunities
from careerlab.pipeline.fingerprint import opportunity_fingerprint as calculate_opportunity_fingerprint
from careerlab.packaging.status import RASCUNHO, check_transition
from careerlab.storage.repository import OpportunityLink, StoredAxisResult, StoredPackage


SCHEMA_VERSION = 4

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS profile_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_hash TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS opportunities (
    fingerprint TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    external_id TEXT,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_opportunities_company ON opportunities(company);
CREATE INDEX IF NOT EXISTS idx_opportunities_source_external ON opportunities(source, external_id);

CREATE TABLE IF NOT EXISTS opportunity_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_fingerprint TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    decided_at TEXT NOT NULL,
    FOREIGN KEY(opportunity_fingerprint) REFERENCES opportunities(fingerprint)
);

CREATE INDEX IF NOT EXISTS idx_decisions_fingerprint ON opportunity_decisions(opportunity_fingerprint);

CREATE TABLE IF NOT EXISTS match_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_fingerprint TEXT NOT NULL,
    algorithm_version TEXT NOT NULL,
    total_score REAL NOT NULL,
    payload_json TEXT NOT NULL,
    calculated_at TEXT NOT NULL,
    FOREIGN KEY(opportunity_fingerprint) REFERENCES opportunities(fingerprint)
);

CREATE INDEX IF NOT EXISTS idx_match_results_fingerprint
    ON match_results(opportunity_fingerprint, id DESC);

CREATE TABLE IF NOT EXISTS opportunity_versions (
    opportunity_fingerprint TEXT NOT NULL,
    opportunity_hash TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(opportunity_fingerprint, opportunity_hash),
    FOREIGN KEY(opportunity_fingerprint) REFERENCES opportunities(fingerprint)
);

CREATE INDEX IF NOT EXISTS idx_opportunity_versions_hash
    ON opportunity_versions(opportunity_hash);

CREATE TABLE IF NOT EXISTS axis_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    axis TEXT NOT NULL,
    algorithm_version TEXT NOT NULL,
    profile_hash TEXT NOT NULL,
    opportunity_fingerprint TEXT NOT NULL,
    opportunity_hash TEXT NOT NULL,
    result_hash TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    calculated_at TEXT NOT NULL,
    FOREIGN KEY(profile_hash) REFERENCES profile_versions(profile_hash),
    FOREIGN KEY(opportunity_fingerprint, opportunity_hash)
        REFERENCES opportunity_versions(opportunity_fingerprint, opportunity_hash)
);

CREATE INDEX IF NOT EXISTS idx_axis_results_opportunity_axis
    ON axis_results(opportunity_fingerprint, axis, id DESC);
CREATE INDEX IF NOT EXISTS idx_axis_results_profile
    ON axis_results(profile_hash, id DESC);

CREATE TABLE IF NOT EXISTS opportunity_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL,
    related_fingerprint TEXT NOT NULL,
    relation TEXT NOT NULL,
    rule TEXT NOT NULL,
    evidence TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(fingerprint, related_fingerprint),
    FOREIGN KEY(fingerprint) REFERENCES opportunities(fingerprint),
    FOREIGN KEY(related_fingerprint) REFERENCES opportunities(fingerprint)
);

CREATE INDEX IF NOT EXISTS idx_opportunity_links_related
    ON opportunity_links(related_fingerprint);

CREATE TABLE IF NOT EXISTS application_packages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_fingerprint TEXT NOT NULL,
    profile_hash TEXT NOT NULL,
    opportunity_hash TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    version INTEGER NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(opportunity_fingerprint, content_hash),
    FOREIGN KEY(opportunity_fingerprint) REFERENCES opportunities(fingerprint)
);

CREATE INDEX IF NOT EXISTS idx_application_packages_fingerprint
    ON application_packages(opportunity_fingerprint, id DESC);

CREATE TABLE IF NOT EXISTS application_package_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    package_id INTEGER NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(package_id) REFERENCES application_packages(id)
);

CREATE INDEX IF NOT EXISTS idx_application_package_events_package
    ON application_package_events(package_id, id);
"""


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def opportunity_payload_hash(job: JobOpportunity) -> tuple[str, str]:
    payload_json = _canonical_json(to_dict(job))
    return _sha256_text(payload_json), payload_json


def _profile_payload_json(profile: CandidateProfile) -> str:
    # Mantém o formato histórico usado desde schema v1 para não mudar profile_hash.
    return json.dumps(to_dict(profile), ensure_ascii=False, sort_keys=True)


class SQLiteOpportunityRepository:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path, timeout=5.0)
        if os.name == "posix":
            os.chmod(self.database_path, 0o600)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _backfill_current_opportunity_versions(self, connection: sqlite3.Connection) -> None:
        rows = connection.execute(
            "SELECT fingerprint, payload_json FROM opportunities ORDER BY fingerprint"
        ).fetchall()
        now = datetime.now(timezone.utc).isoformat()
        for row in rows:
            payload = json.loads(row["payload_json"])
            canonical_payload = _canonical_json(payload)
            opportunity_hash = _sha256_text(canonical_payload)
            connection.execute(
                """
                INSERT OR IGNORE INTO opportunity_versions (
                    opportunity_fingerprint, opportunity_hash, payload_json, created_at
                ) VALUES (?, ?, ?, ?)
                """,
                (row["fingerprint"], opportunity_hash, canonical_payload, now),
            )

    def initialize(self) -> None:
        with self._connect() as connection:
            current_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if current_version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Banco usa schema {current_version}, superior ao suportado ({SCHEMA_VERSION})."
                )

            connection.executescript(SCHEMA)

            if current_version == 0:
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif current_version == 1:
                self._backfill_current_opportunity_versions(connection)
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif current_version < SCHEMA_VERSION:
                # v2 -> v3 -> v4 são aditivas: opportunity_links e application_packages* já foram criadas acima.
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

            # PRAGMA synchronous não pode ser alterado com transação pendente.
            connection.commit()
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")

    def get_latest_profile_with_hash(self) -> tuple[str, CandidateProfile] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT profile_hash, payload_json FROM profile_versions ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return None
        return row["profile_hash"], profile_from_dict(json.loads(row["payload_json"]))

    def schema_version(self) -> int:
        with self._connect() as connection:
            return int(connection.execute("PRAGMA user_version").fetchone()[0])

    def store_profile(self, profile: CandidateProfile) -> str:
        payload = _profile_payload_json(profile)
        profile_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO profile_versions (
                    profile_hash, payload_json, created_at
                ) VALUES (?, ?, ?)
                """,
                (profile_hash, payload, datetime.now(timezone.utc).isoformat()),
            )
        return profile_hash

    def get_latest_profile(self) -> CandidateProfile | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json FROM profile_versions ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if row is None:
            return None
        return profile_from_dict(json.loads(row["payload_json"]))

    def _store_opportunity_version(
        self,
        connection: sqlite3.Connection,
        fingerprint: str,
        job: JobOpportunity,
    ) -> str:
        opportunity_hash, payload_json = opportunity_payload_hash(job)
        connection.execute(
            """
            INSERT OR IGNORE INTO opportunity_versions (
                opportunity_fingerprint, opportunity_hash, payload_json, created_at
            ) VALUES (?, ?, ?, ?)
            """,
            (
                fingerprint,
                opportunity_hash,
                payload_json,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        return opportunity_hash

    def upsert_opportunity(self, job: JobOpportunity) -> str:
        fingerprint = calculate_opportunity_fingerprint(job)
        now = datetime.now(timezone.utc).isoformat()
        payload = json.dumps(to_dict(job), ensure_ascii=False, sort_keys=True)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO opportunities (
                    fingerprint, source, external_id, title, company,
                    payload_json, first_seen_at, last_seen_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(fingerprint) DO UPDATE SET
                    source = excluded.source,
                    external_id = excluded.external_id,
                    title = excluded.title,
                    company = excluded.company,
                    payload_json = excluded.payload_json,
                    last_seen_at = excluded.last_seen_at
                """,
                (
                    fingerprint,
                    job.source,
                    job.external_id,
                    job.title,
                    job.company,
                    payload,
                    now,
                    now,
                ),
            )
            self._store_opportunity_version(connection, fingerprint, job)
            self._link_repeated_opportunities(connection, fingerprint, job, now)
        return fingerprint

    def _link_repeated_opportunities(
        self,
        connection: sqlite3.Connection,
        fingerprint: str,
        job: JobOpportunity,
        now: str,
    ) -> None:
        """Registra vínculos com vagas já conhecidas; nunca altera nem apaga vagas."""
        rows = connection.execute(
            "SELECT fingerprint, payload_json, first_seen_at FROM opportunities "
            "WHERE fingerprint != ? ORDER BY first_seen_at, fingerprint",
            (fingerprint,),
        ).fetchall()
        for row in rows:
            other = job_from_dict(json.loads(row["payload_json"]))
            evidence = compare_opportunities(job, other)
            if evidence is None:
                continue
            reverse = connection.execute(
                "SELECT 1 FROM opportunity_links WHERE fingerprint = ? AND related_fingerprint = ?",
                (row["fingerprint"], fingerprint),
            ).fetchone()
            if reverse is not None:
                # Par já registrado no sentido oposto (reingestão da vaga mais antiga).
                if evidence.relation == DUPLICADA:
                    connection.execute(
                        "UPDATE opportunity_links SET relation = ?, rule = ?, evidence = ? "
                        "WHERE fingerprint = ? AND related_fingerprint = ?",
                        (evidence.relation, evidence.rule, evidence.evidence,
                         row["fingerprint"], fingerprint),
                    )
                continue
            # A vaga já conhecida é a referência; a recém-chegada aponta para ela.
            connection.execute(
                """
                INSERT INTO opportunity_links (
                    fingerprint, related_fingerprint, relation, rule, evidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(fingerprint, related_fingerprint) DO UPDATE SET
                    relation = excluded.relation,
                    rule = excluded.rule,
                    evidence = excluded.evidence
                WHERE excluded.relation = ?
                """,
                (fingerprint, row["fingerprint"], evidence.relation, evidence.rule,
                 evidence.evidence, now, DUPLICADA),
            )

    def list_opportunity_links(
        self, fingerprint: str | None = None, relation: str | None = None
    ) -> list[OpportunityLink]:
        clauses, params = [], []
        if fingerprint is not None:
            clauses.append("(fingerprint = ? OR related_fingerprint = ?)")
            params += [fingerprint, fingerprint]
        if relation is not None:
            clauses.append("relation = ?")
            params.append(relation)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM opportunity_links {where} ORDER BY id", params
            ).fetchall()
        return [
            OpportunityLink(
                fingerprint=row["fingerprint"],
                related_fingerprint=row["related_fingerprint"],
                relation=row["relation"],
                rule=row["rule"],
                evidence=row["evidence"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def get_opportunity(self, fingerprint: str) -> JobOpportunity | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json FROM opportunities WHERE fingerprint = ?",
                (fingerprint,),
            ).fetchone()
        if row is None:
            return None
        return job_from_dict(json.loads(row["payload_json"]))

    def get_opportunity_version(
        self, fingerprint: str, opportunity_hash: str
    ) -> JobOpportunity | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT payload_json
                FROM opportunity_versions
                WHERE opportunity_fingerprint = ? AND opportunity_hash = ?
                """,
                (fingerprint, opportunity_hash),
            ).fetchone()
        if row is None:
            return None
        return job_from_dict(json.loads(row["payload_json"]))

    def list_opportunities(self, limit: int = 100) -> list[tuple[str, JobOpportunity]]:
        if limit < 1:
            raise ValueError("limit deve ser maior que zero")
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT fingerprint, payload_json
                FROM opportunities
                ORDER BY last_seen_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [(row["fingerprint"], job_from_dict(json.loads(row["payload_json"]))) for row in rows]

    def record_decision(self, decision: OpportunityDecision) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO opportunity_decisions (
                    opportunity_fingerprint, status, reason, decided_at
                ) VALUES (?, ?, ?, ?)
                """,
                (
                    decision.opportunity_fingerprint,
                    decision.status.value,
                    decision.reason,
                    decision.decided_at.isoformat(),
                ),
            )

    def record_match_result(self, fingerprint: str, result: MatchResult) -> None:
        payload = json.dumps(to_dict(result), ensure_ascii=False, sort_keys=True)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO match_results (
                    opportunity_fingerprint, algorithm_version, total_score,
                    payload_json, calculated_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    fingerprint,
                    result.algorithm_version,
                    result.total_score,
                    payload,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def get_latest_match_result(self, fingerprint: str) -> MatchResult | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT payload_json
                FROM match_results
                WHERE opportunity_fingerprint = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (fingerprint,),
            ).fetchone()
        if row is None:
            return None
        return match_from_dict(json.loads(row["payload_json"]))

    def _axis_row_to_record(self, row: sqlite3.Row) -> StoredAxisResult:
        return StoredAxisResult(
            id=int(row["id"]),
            axis=str(row["axis"]),
            algorithm_version=str(row["algorithm_version"]),
            profile_hash=str(row["profile_hash"]),
            opportunity_fingerprint=str(row["opportunity_fingerprint"]),
            opportunity_hash=str(row["opportunity_hash"]),
            result_hash=str(row["result_hash"]),
            payload=json.loads(row["payload_json"]),
            calculated_at=datetime.fromisoformat(row["calculated_at"]),
        )

    def record_axis_result(
        self,
        *,
        axis: str,
        algorithm_version: str,
        profile_hash: str,
        opportunity_fingerprint: str,
        opportunity: JobOpportunity,
        payload: dict[str, Any],
    ) -> StoredAxisResult:
        if not axis.strip():
            raise ValueError("axis não pode ser vazio")
        if not algorithm_version.strip():
            raise ValueError("algorithm_version não pode ser vazio")

        expected_fingerprint = calculate_opportunity_fingerprint(opportunity)
        if opportunity_fingerprint != expected_fingerprint:
            raise ValueError(
                "opportunity_fingerprint não corresponde ao conteúdo fornecido"
            )

        payload_json = _canonical_json(payload)

        with self._connect() as connection:
            profile_exists = connection.execute(
                "SELECT 1 FROM profile_versions WHERE profile_hash = ?",
                (profile_hash,),
            ).fetchone()
            if profile_exists is None:
                raise ValueError("profile_hash não existe em profile_versions")

            opportunity_exists = connection.execute(
                "SELECT 1 FROM opportunities WHERE fingerprint = ?",
                (opportunity_fingerprint,),
            ).fetchone()
            if opportunity_exists is None:
                raise ValueError("oportunidade ainda não foi importada")

            opportunity_hash = self._store_opportunity_version(
                connection,
                opportunity_fingerprint,
                opportunity,
            )

            identity = {
                "axis": axis,
                "algorithm_version": algorithm_version,
                "profile_hash": profile_hash,
                "opportunity_fingerprint": opportunity_fingerprint,
                "opportunity_hash": opportunity_hash,
                "payload": payload,
            }
            result_hash = _sha256_text(_canonical_json(identity))
            calculated_at = datetime.now(timezone.utc).isoformat()

            connection.execute(
                """
                INSERT OR IGNORE INTO axis_results (
                    axis, algorithm_version, profile_hash,
                    opportunity_fingerprint, opportunity_hash,
                    result_hash, payload_json, calculated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    axis,
                    algorithm_version,
                    profile_hash,
                    opportunity_fingerprint,
                    opportunity_hash,
                    result_hash,
                    payload_json,
                    calculated_at,
                ),
            )

            row = connection.execute(
                "SELECT * FROM axis_results WHERE result_hash = ?",
                (result_hash,),
            ).fetchone()

        if row is None:
            raise RuntimeError("resultado multi-eixo não pôde ser recuperado")
        return self._axis_row_to_record(row)

    def get_latest_axis_result(
        self, opportunity_fingerprint: str, axis: str
    ) -> StoredAxisResult | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM axis_results
                WHERE opportunity_fingerprint = ? AND axis = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (opportunity_fingerprint, axis),
            ).fetchone()
        if row is None:
            return None
        return self._axis_row_to_record(row)

    def list_axis_results(
        self,
        opportunity_fingerprint: str,
        axis: str | None = None,
        limit: int = 100,
    ) -> list[StoredAxisResult]:
        if limit < 1:
            raise ValueError("limit deve ser maior que zero")

        query = "SELECT * FROM axis_results WHERE opportunity_fingerprint = ?"
        params: list[Any] = [opportunity_fingerprint]
        if axis is not None:
            query += " AND axis = ?"
            params.append(axis)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)

        with self._connect() as connection:
            rows = connection.execute(query, tuple(params)).fetchall()
        return [self._axis_row_to_record(row) for row in rows]

    # --- pacote de candidatura -------------------------------------------------

    def _package_row_to_record(
        self, connection: sqlite3.Connection, row: sqlite3.Row
    ) -> StoredPackage:
        events = connection.execute(
            "SELECT from_status, to_status, note, created_at "
            "FROM application_package_events WHERE package_id = ? ORDER BY id",
            (row["id"],),
        ).fetchall()
        return StoredPackage(
            id=int(row["id"]),
            opportunity_fingerprint=row["opportunity_fingerprint"],
            profile_hash=row["profile_hash"],
            opportunity_hash=row["opportunity_hash"],
            content_hash=row["content_hash"],
            version=int(row["version"]),
            status=row["status"],
            payload=json.loads(row["payload_json"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            events=tuple(dict(e) for e in events),
        )

    def record_package(
        self, fingerprint: str, payload: dict[str, Any]
    ) -> tuple[StoredPackage, bool]:
        """Grava o pacote como rascunho. Idempotente: mesmo conteúdo devolve o existente."""
        payload_json = _canonical_json(payload)
        content_hash = _sha256_text(payload_json)
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            if connection.execute(
                "SELECT 1 FROM opportunities WHERE fingerprint = ?", (fingerprint,)
            ).fetchone() is None:
                raise ValueError("oportunidade ainda não foi importada")
            existing = connection.execute(
                "SELECT * FROM application_packages WHERE opportunity_fingerprint = ? "
                "AND content_hash = ?",
                (fingerprint, content_hash),
            ).fetchone()
            if existing is not None:
                return self._package_row_to_record(connection, existing), False
            version = int(
                connection.execute(
                    "SELECT COALESCE(MAX(version), 0) FROM application_packages "
                    "WHERE opportunity_fingerprint = ?",
                    (fingerprint,),
                ).fetchone()[0]
            ) + 1
            cursor = connection.execute(
                """
                INSERT INTO application_packages (
                    opportunity_fingerprint, profile_hash, opportunity_hash, content_hash,
                    version, status, payload_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fingerprint,
                    payload["profile_hash"],
                    payload["opportunity_hash"],
                    content_hash,
                    version,
                    RASCUNHO,
                    payload_json,
                    now,
                    now,
                ),
            )
            connection.execute(
                "INSERT INTO application_package_events (package_id, from_status, to_status, note, created_at) "
                "VALUES (?, NULL, ?, ?, ?)",
                (cursor.lastrowid, RASCUNHO, "pacote gerado", now),
            )
            row = connection.execute(
                "SELECT * FROM application_packages WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._package_row_to_record(connection, row), True

    def get_latest_package(self, fingerprint: str) -> StoredPackage | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM application_packages WHERE opportunity_fingerprint = ? "
                "ORDER BY id DESC LIMIT 1",
                (fingerprint,),
            ).fetchone()
            return None if row is None else self._package_row_to_record(connection, row)

    def list_packages(self, fingerprint: str) -> list[StoredPackage]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM application_packages WHERE opportunity_fingerprint = ? ORDER BY id",
                (fingerprint,),
            ).fetchall()
            return [self._package_row_to_record(connection, r) for r in rows]

    def transition_package(self, package_id: int, new_status: str, note: str = "") -> StoredPackage:
        """Muda o status seguindo o fluxo permitido e registra o evento."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM application_packages WHERE id = ?", (package_id,)
            ).fetchone()
            if row is None:
                raise ValueError("pacote não encontrado")
            check_transition(row["status"], new_status)
            connection.execute(
                "UPDATE application_packages SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, package_id),
            )
            connection.execute(
                "INSERT INTO application_package_events (package_id, from_status, to_status, note, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (package_id, row["status"], new_status, note, now),
            )
            updated = connection.execute(
                "SELECT * FROM application_packages WHERE id = ?", (package_id,)
            ).fetchone()
            return self._package_row_to_record(connection, updated)
