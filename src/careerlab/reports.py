"""Fila de revisão e relatório de candidaturas, somente leitura.

Nada aqui grava no banco, altera MatchResult ou aprende com decisões. Usa só
o que já existe: notas registradas (ou calculadas em memória) e a última
decisão humana de cada vaga.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from careerlab.io.serialization import job_from_dict
from careerlab.matching.v1 import recommendation_band
from careerlab.web.data import (
    MAX_JOBS,
    DataUnavailable,
    _latest_profile,
    _match,
    _transition,
    open_readonly,
)

# Status acompanhados no relatório de candidaturas, na ordem do funil.
APPLICATION_STATUSES = ("application_prepared", "applied", "interview", "offer", "rejected")
OLDEST_PER_STATUS = 5


@dataclass(slots=True)
class ReviewItem:
    fingerprint: str
    title: str
    company: str
    source: str
    adherence: float | None
    adherence_band: str | None
    potential: float | None
    potential_band: str | None


@dataclass(slots=True)
class StalledItem:
    fingerprint: str
    title: str
    company: str
    since: str
    days: int


@dataclass(slots=True)
class StatusReport:
    status: str
    count: int
    oldest: list[StalledItem] = field(default_factory=list)


def load_review_queue(database_path: Path, limit: int | None = None) -> list[ReviewItem]:
    """Vagas sem nenhuma decisão do dono, da maior aderência para a menor."""
    connection = open_readonly(database_path)
    try:
        profile = _latest_profile(connection)
        rows = connection.execute(
            "SELECT o.fingerprint, o.payload_json FROM opportunities o "
            "WHERE NOT EXISTS (SELECT 1 FROM opportunity_decisions d "
            "WHERE d.opportunity_fingerprint = o.fingerprint) "
            "ORDER BY o.last_seen_at DESC LIMIT ?",
            (MAX_JOBS,),
        ).fetchall()
        items: list[ReviewItem] = []
        for r in rows:
            fp = r["fingerprint"]
            job = job_from_dict(json.loads(r["payload_json"]))
            match, _ = _match(connection, profile, job, fp)
            transition, _ = _transition(connection, profile, job, fp)
            score = (transition or {}).get("score")
            items.append(
                ReviewItem(
                    fingerprint=fp,
                    title=job.title,
                    company=job.company,
                    source=job.source,
                    adherence=match.total_score if match else None,
                    adherence_band=recommendation_band(match) if match else None,
                    potential=None if score is None else float(score),
                    potential_band=(transition or {}).get("band"),
                )
            )
    except sqlite3.Error as exc:
        raise DataUnavailable("falha ao ler o banco") from exc
    finally:
        connection.close()
    items.sort(key=lambda i: (i.adherence is None, -(i.adherence or 0), i.company, i.title))
    return items[:limit] if limit else items


def _days_since(iso: str, now: datetime) -> int:
    try:
        moment = datetime.fromisoformat(iso)
    except ValueError:
        return 0
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max(0, (now - moment).days)


def load_application_report(
    database_path: Path, now: datetime | None = None, oldest: int = OLDEST_PER_STATUS
) -> list[StatusReport]:
    """Contagem por status (última decisão de cada vaga) e as mais antigas paradas."""
    now = now or datetime.now(timezone.utc)
    connection = open_readonly(database_path)
    try:
        rows = connection.execute(
            "SELECT d.opportunity_fingerprint AS fp, d.status, d.decided_at, o.payload_json "
            "FROM opportunity_decisions d JOIN opportunities o ON o.fingerprint = d.opportunity_fingerprint "
            "WHERE d.id = (SELECT MAX(id) FROM opportunity_decisions "
            "WHERE opportunity_fingerprint = d.opportunity_fingerprint) "
            "ORDER BY d.decided_at ASC, d.id ASC"
        ).fetchall()
        report = {s: StatusReport(s, 0) for s in APPLICATION_STATUSES}
        for r in rows:
            entry = report.get(r["status"])
            if entry is None:
                continue
            entry.count += 1
            if len(entry.oldest) < oldest:
                job = job_from_dict(json.loads(r["payload_json"]))
                entry.oldest.append(
                    StalledItem(r["fp"], job.title, job.company, r["decided_at"], _days_since(r["decided_at"], now))
                )
    except sqlite3.Error as exc:
        raise DataUnavailable("falha ao ler o banco") from exc
    finally:
        connection.close()
    return [report[s] for s in APPLICATION_STATUSES]
