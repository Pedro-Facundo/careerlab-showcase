from __future__ import annotations

import sqlite3
import threading
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from careerlab import cli
from careerlab.domain.models import (
    CandidateProfile,
    JobOpportunity,
    OpportunityDecision,
    OpportunityStatus,
)
from careerlab.matching.v1_2 import score_opportunity_v1_2
from careerlab.reports import load_application_report, load_review_queue
from careerlab.storage.sqlite import SQLiteOpportunityRepository
from careerlab.web.server import create_server

NOW = datetime(2026, 12, 11, tzinfo=timezone.utc)


def _job(ext: str, title: str, skills: tuple[str, ...]) -> JobOpportunity:
    return JobOpportunity(
        source="fixture", external_id=ext, title=title, company="Empresa Sintética",
        description="Descrição sintética", required_skills=skills,
    )


def _decide(repo, fp, status, days_ago):
    repo.record_decision(
        OpportunityDecision(fp, status, "", decided_at=NOW - timedelta(days=days_ago))
    )


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "r.db"
    repo = SQLiteOpportunityRepository(path)
    repo.initialize()
    profile = CandidateProfile(headline="Sintético", skills=("Python", "SQL"))
    repo.store_profile(profile)
    fps = {}
    for ext, title, skills in (
        ("1", "Alta aderência", ("Python", "SQL")),
        ("2", "Baixa aderência", ("Cobol", "Fortran")),
        ("3", "Decidida", ("Python",)),
        ("4", "Candidatura nova", ("Python",)),
        ("5", "Candidatura velha", ("Python",)),
        ("6", "Candidatura velha mudou", ("Python",)),
        ("7", "Entrevista", ("Python",)),
    ):
        job = _job(ext, title, skills)
        fps[title] = repo.upsert_opportunity(job)
        repo.record_match_result(fps[title], score_opportunity_v1_2(profile, job))
    _decide(repo, fps["Decidida"], OpportunityStatus.IGNORED, 1)
    _decide(repo, fps["Candidatura nova"], OpportunityStatus.APPLIED, 2)
    _decide(repo, fps["Candidatura velha"], OpportunityStatus.APPLIED, 30)
    _decide(repo, fps["Candidatura velha mudou"], OpportunityStatus.APPLIED, 40)
    _decide(repo, fps["Candidatura velha mudou"], OpportunityStatus.REJECTED, 5)
    _decide(repo, fps["Entrevista"], OpportunityStatus.INTERVIEW, 10)
    return path


def test_fila_so_vagas_sem_decisao_ordenada_por_aderencia(db: Path) -> None:
    items = load_review_queue(db)
    assert [i.title for i in items] == ["Alta aderência", "Baixa aderência"]
    assert items[0].adherence > items[1].adherence
    assert items[0].potential_band is not None
    assert len(load_review_queue(db, limit=1)) == 1


def test_relatorio_conta_por_status_e_ordena_mais_antigas(db: Path) -> None:
    report = {r.status: r for r in load_application_report(db, now=NOW)}
    assert list(report) == ["application_prepared", "applied", "interview", "offer", "rejected"]
    assert report["applied"].count == 2  # a vaga que virou rejected não conta mais
    assert [i.title for i in report["applied"].oldest] == ["Candidatura velha", "Candidatura nova"]
    assert report["applied"].oldest[0].days == 30
    assert report["rejected"].count == 1 and report["interview"].count == 1
    assert report["offer"].count == 0 and report["application_prepared"].count == 0


def test_cli_e_leitura_pura(db: Path, capsys) -> None:
    def snapshot():
        with sqlite3.connect(db) as c:
            return [tuple(c.execute(f"SELECT COUNT(*) FROM {t}").fetchone())
                    for t in ("opportunities", "opportunity_decisions", "match_results", "axis_results")]

    before = snapshot()
    parser = cli.build_parser()
    for argv in (["review-queue", "--db", str(db)], ["applications-report", "--db", str(db)]):
        args = parser.parse_args(argv)
        assert args.func(args) == 0
    out = capsys.readouterr().out
    assert "Alta aderência" in out and "applied: 2" in out and "Decidida" not in out
    assert snapshot() == before


def test_cli_banco_inexistente_nao_cria_arquivo(tmp_path: Path) -> None:
    missing = tmp_path / "nada.db"
    args = cli.build_parser().parse_args(["review-queue", "--db", str(missing)])
    with pytest.raises(SystemExit):
        args.func(args)
    assert not missing.exists()


def test_paginas_web(db: Path) -> None:
    server = create_server(db, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        body = urllib.request.urlopen(base + "/revisar", timeout=5).read().decode()
        assert "Para revisar" in body and "Alta aderência" in body and "Decidida" not in body
        body = urllib.request.urlopen(base + "/candidaturas", timeout=5).read().decode()
        assert "applied: 2" in body and "Candidatura velha" in body
    finally:
        server.shutdown()
        server.server_close()
