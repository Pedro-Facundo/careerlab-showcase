from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from careerlab.assessment import build_assessment
from careerlab.io.serialization import job_from_dict, match_from_dict, profile_from_dict, to_dict
from careerlab.matching.v1 import recommendation_band
from careerlab.matching.v1_2 import score_opportunity_v1_2
from careerlab.storage.sqlite import SCHEMA_VERSION
from careerlab.transition import evaluate_transition_potential_v0_2

TRANSITION_AXES = ("transition_potential", "transition")
MAX_JOBS = 500
STALE_AFTER = timedelta(days=7)
# Faixas de transição que, sozinhas, pedem olhar humano.
REVIEW_TRANSITION_BANDS = {"review", "unknown"}


class DataUnavailable(RuntimeError):
    """Banco ausente, ilegível ou com schema incompatível (mensagem sem caminhos)."""


@dataclass(slots=True)
class JobRow:
    fingerprint: str
    title: str
    company: str
    source: str
    location: str | None
    last_seen_at: str
    score: float | None
    match_band: str | None
    match_origin: str  # "registrado", "calculado agora" ou "indisponivel"
    transition_band: str | None
    transition_origin: str
    decision: str | None
    review_reasons: list[str] = field(default_factory=list)

    @property
    def needs_review(self) -> bool:
        return bool(self.review_reasons)


@dataclass(slots=True)
class Overview:
    jobs: list[JobRow]
    total: int
    newest_seen_at: str | None
    stale: bool
    has_profile: bool


def open_readonly(database_path: Path) -> sqlite3.Connection:
    """Abre o banco só para leitura. Nunca cria arquivo nem aplica migração."""
    path = Path(database_path)
    if not path.is_file():
        raise DataUnavailable("banco de dados não encontrado")
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        version = int(connection.execute("PRAGMA user_version").fetchone()[0])
    except sqlite3.Error as exc:
        raise DataUnavailable("banco de dados ilegível") from exc
    if version != SCHEMA_VERSION:
        connection.close()
        raise DataUnavailable(
            f"schema do banco ({version}) diferente do suportado ({SCHEMA_VERSION})"
        )
    return connection


def _latest_profile(connection: sqlite3.Connection):
    row = connection.execute(
        "SELECT payload_json FROM profile_versions ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return profile_from_dict(json.loads(row["payload_json"])) if row else None


def _stored_match(connection: sqlite3.Connection, fingerprint: str):
    row = connection.execute(
        "SELECT payload_json FROM match_results WHERE opportunity_fingerprint = ? "
        "ORDER BY id DESC LIMIT 1",
        (fingerprint,),
    ).fetchone()
    return match_from_dict(json.loads(row["payload_json"])) if row else None


def _stored_transition(connection: sqlite3.Connection, fingerprint: str) -> dict[str, Any] | None:
    placeholders = ",".join("?" for _ in TRANSITION_AXES)
    row = connection.execute(
        f"SELECT payload_json FROM axis_results WHERE opportunity_fingerprint = ? "
        f"AND axis IN ({placeholders}) ORDER BY id DESC LIMIT 1",
        (fingerprint, *TRANSITION_AXES),
    ).fetchone()
    return json.loads(row["payload_json"]) if row else None


def _latest_decision(connection: sqlite3.Connection, fingerprint: str) -> dict[str, str] | None:
    row = connection.execute(
        "SELECT status, reason, decided_at FROM opportunity_decisions "
        "WHERE opportunity_fingerprint = ? ORDER BY id DESC LIMIT 1",
        (fingerprint,),
    ).fetchone()
    return dict(row) if row else None


def _transition(connection, profile, job, fingerprint) -> tuple[dict[str, Any] | None, str]:
    """Eixo de transição: registrado se existir; senão calculado só em memória."""
    stored = _stored_transition(connection, fingerprint)
    if stored is not None:
        return stored, "registrado"
    if profile is None:
        return None, "indisponivel"
    return to_dict(evaluate_transition_potential_v0_2(profile, job)), "calculado agora"


def _match(connection, profile, job, fingerprint):
    stored = _stored_match(connection, fingerprint)
    if stored is not None:
        return stored, "registrado"
    if profile is None:
        return None, "indisponivel"
    return score_opportunity_v1_2(profile, job), "calculado agora"


def review_reasons(
    match_band: str | None, transition: dict[str, Any] | None, decision: dict | None
) -> list[str]:
    """Motivos para pedir revisão do dono. Vazio quando já há decisão humana."""
    if decision is not None:
        return []
    reasons: list[str] = []
    if transition is not None:
        band = transition.get("band")
        if band in REVIEW_TRANSITION_BANDS:
            reasons.append(f"transição em faixa '{band}'")
        if transition.get("unresolved_constraints"):
            reasons.append("restrições da vaga sem resolução")
    if match_band == "review":
        reasons.append("nota na faixa de revisão")
    return reasons


def _row(connection, profile, fingerprint, job, last_seen_at) -> JobRow:
    match, match_origin = _match(connection, profile, job, fingerprint)
    transition, transition_origin = _transition(connection, profile, job, fingerprint)
    decision = _latest_decision(connection, fingerprint)
    match_band = recommendation_band(match) if match else None
    return JobRow(
        fingerprint=fingerprint,
        title=job.title,
        company=job.company,
        source=job.source,
        location=job.location,
        last_seen_at=last_seen_at,
        score=match.total_score if match else None,
        match_band=match_band,
        match_origin=match_origin,
        transition_band=(transition or {}).get("band"),
        transition_origin=transition_origin,
        decision=decision["status"] if decision else None,
        review_reasons=review_reasons(match_band, transition, decision),
    )


def load_overview(database_path: Path, now: datetime | None = None) -> Overview:
    now = now or datetime.now(timezone.utc)
    connection = open_readonly(database_path)
    try:
        profile = _latest_profile(connection)
        total = int(connection.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0])
        rows = connection.execute(
            "SELECT fingerprint, payload_json, last_seen_at FROM opportunities "
            "ORDER BY last_seen_at DESC LIMIT ?",
            (MAX_JOBS,),
        ).fetchall()
        jobs = [
            _row(connection, profile, r["fingerprint"], job_from_dict(json.loads(r["payload_json"])), r["last_seen_at"])
            for r in rows
        ]
    except sqlite3.Error as exc:
        raise DataUnavailable("falha ao ler o banco") from exc
    finally:
        connection.close()

    newest = rows[0]["last_seen_at"] if rows else None
    stale = False
    if newest:
        try:
            stale = now - datetime.fromisoformat(newest) > STALE_AFTER
        except ValueError:
            stale = True
    jobs.sort(key=lambda j: (j.score is None, -(j.score or 0), j.company, j.title))
    return Overview(jobs=jobs, total=total, newest_seen_at=newest, stale=stale, has_profile=profile is not None)


def load_detail(database_path: Path, fingerprint: str) -> dict[str, Any] | None:
    connection = open_readonly(database_path)
    try:
        row = connection.execute(
            "SELECT payload_json, first_seen_at, last_seen_at FROM opportunities WHERE fingerprint = ?",
            (fingerprint,),
        ).fetchone()
        if row is None:
            return None
        profile = _latest_profile(connection)
        job = job_from_dict(json.loads(row["payload_json"]))
        match, match_origin = _match(connection, profile, job, fingerprint)
        transition, transition_origin = _transition(connection, profile, job, fingerprint)
        decisions = [
            dict(r)
            for r in connection.execute(
                "SELECT status, reason, decided_at FROM opportunity_decisions "
                "WHERE opportunity_fingerprint = ? ORDER BY id DESC LIMIT 20",
                (fingerprint,),
            )
        ]
    except sqlite3.Error as exc:
        raise DataUnavailable("falha ao ler o banco") from exc
    finally:
        connection.close()
    match_band = recommendation_band(match) if match else None
    return {
        "fingerprint": fingerprint,
        "job": to_dict(job),
        "first_seen_at": row["first_seen_at"],
        "last_seen_at": row["last_seen_at"],
        "match": to_dict(match) if match else None,
        "match_band": match_band,
        "match_origin": match_origin,
        "transition": transition,
        "transition_origin": transition_origin,
        "decisions": decisions,
        "review_reasons": review_reasons(match_band, transition, decisions[0] if decisions else None),
        "has_profile": profile is not None,
        "assessment": build_assessment(to_dict(match) if match else None, match_band, transition),
    }


def apply_filters(
    jobs: list[JobRow],
    *,
    q: str = "",
    source: str = "",
    match_band: str = "",
    transition: str = "",
    review_only: bool = False,
) -> list[JobRow]:
    needle = q.strip().casefold()
    out = []
    for job in jobs:
        if needle and needle not in f"{job.title} {job.company}".casefold():
            continue
        if source and job.source != source:
            continue
        if match_band and job.match_band != match_band:
            continue
        if transition and job.transition_band != transition:
            continue
        if review_only and not job.needs_review:
            continue
        out.append(job)
    return out


def load_package(database_path: Path, fingerprint: str) -> dict[str, Any] | None:
    """Pacote de candidatura mais recente da vaga, só leitura. None se não houver."""
    connection = open_readonly(database_path)
    try:
        row = connection.execute(
            "SELECT * FROM application_packages WHERE opportunity_fingerprint = ? "
            "ORDER BY id DESC LIMIT 1",
            (fingerprint,),
        ).fetchone()
        if row is None:
            return None
        events = [
            dict(r)
            for r in connection.execute(
                "SELECT from_status, to_status, note, created_at "
                "FROM application_package_events WHERE package_id = ? ORDER BY id",
                (row["id"],),
            )
        ]
        return {
            "fingerprint": fingerprint,
            "version": row["version"],
            "status": row["status"],
            "created_at": row["created_at"],
            "payload": json.loads(row["payload_json"]),
            "events": events,
        }
    except sqlite3.Error as exc:
        raise DataUnavailable("falha ao ler o banco") from exc
    finally:
        connection.close()
