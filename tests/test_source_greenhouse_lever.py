import copy
import json
from pathlib import Path

import pytest

from careerlab.cli import build_parser
from careerlab.domain.models import WorkMode
from careerlab.pipeline.ingestion import ingest_opportunities
from careerlab.sources.greenhouse import GreenhouseError, GreenhouseSource, job_from_greenhouse
from careerlab.sources.lever import LeverError, LeverSource, job_from_lever
from careerlab.storage.sqlite import SQLiteOpportunityRepository

FIX = Path(__file__).parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class Fake:
    def __init__(self, payload):
        self.payload, self.urls = payload, []

    def __call__(self, url, timeout):
        self.urls.append(url)
        return copy.deepcopy(self.payload)


def test_greenhouse_conversao() -> None:
    job = job_from_greenhouse(_load("greenhouse/vagas.json")["jobs"][0], "exemplo")
    assert job.source == "greenhouse" and job.external_id == "7001"
    assert job.company == "Exemplo SA"
    assert job.work_mode is WorkMode.REMOTE
    assert "<" not in job.description and "dados & pipelines" in job.description
    assert job.published_at is not None and job.published_at.tzinfo is not None


def test_greenhouse_url_filtros_e_limite() -> None:
    api = Fake(_load("greenhouse/vagas.json"))
    source = GreenhouseSource("exemplo", fetcher=api)
    assert len(list(source.collect())) == 3
    assert api.urls == ["https://boards-api.greenhouse.io/v1/boards/exemplo/jobs?content=true"]
    assert [j.external_id for j in GreenhouseSource("exemplo", term="designer", fetcher=Fake(_load("greenhouse/vagas.json"))).collect()] == ["7002"]
    remotas = GreenhouseSource("exemplo", remote=True, fetcher=Fake(_load("greenhouse/vagas.json"))).collect()
    assert [j.external_id for j in remotas] == ["7001", "7003"]
    assert len(list(GreenhouseSource("exemplo", limit=1, fetcher=Fake(_load("greenhouse/vagas.json"))).collect())) == 1


def test_greenhouse_erros() -> None:
    with pytest.raises(GreenhouseError):
        list(GreenhouseSource("exemplo", fetcher=lambda u, t: {"x": 1}).collect())
    with pytest.raises(GreenhouseError):
        list(GreenhouseSource("", fetcher=lambda u, t: {}).collect())


def test_lever_conversao() -> None:
    jobs = _load("lever/vagas.json")
    job = job_from_lever(jobs[0], "exemplo")
    assert job.source == "lever" and job.external_id == "aaaa-0001"
    assert job.work_mode is WorkMode.REMOTE and job.location == "Brazil"
    assert job.published_at is not None and job.published_at.tzinfo is not None
    outro = job_from_lever(jobs[1], "exemplo")
    assert outro.work_mode is WorkMode.HYBRID and outro.description == "Atenda clientes & times."


def test_lever_url_filtros_e_limite() -> None:
    api = Fake(_load("lever/vagas.json"))
    assert len(list(LeverSource("exemplo", fetcher=api).collect())) == 3
    assert api.urls == ["https://api.lever.co/v0/postings/exemplo?mode=json"]
    assert [j.external_id for j in LeverSource("exemplo", term="suporte", fetcher=Fake(_load("lever/vagas.json"))).collect()] == ["aaaa-0002"]
    assert [j.external_id for j in LeverSource("exemplo", remote=True, fetcher=Fake(_load("lever/vagas.json"))).collect()] == ["aaaa-0001"]
    assert len(list(LeverSource("exemplo", limit=2, fetcher=Fake(_load("lever/vagas.json"))).collect())) == 2


def test_lever_resposta_invalida() -> None:
    with pytest.raises(LeverError):
        list(LeverSource("exemplo", fetcher=lambda u, t: {"x": 1}).collect())


def test_mesma_vaga_duas_vezes_vira_uma(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "c.db")
    repository.initialize()
    gh = list(GreenhouseSource("exemplo", fetcher=Fake(_load("greenhouse/vagas.json"))).collect())
    lv = list(LeverSource("exemplo", fetcher=Fake(_load("lever/vagas.json"))).collect())
    report = ingest_opportunities(repository, gh + gh + lv + lv)
    assert report.received == 12
    assert report.unique == 6
    assert len(repository.list_opportunities()) == 6


@pytest.mark.parametrize("nome,modulo,arq", [("greenhouse", "greenhouse", "greenhouse/vagas.json"), ("lever", "lever", "lever/vagas.json")])
def test_cli_dry_run_nao_grava(tmp_path, monkeypatch, capsys, nome, modulo, arq) -> None:
    import importlib

    mod = importlib.import_module(f"careerlab.sources.{modulo}")
    monkeypatch.setattr(mod, "_http_fetch", Fake(_load(arq)))
    db = tmp_path / "x.db"
    args = build_parser().parse_args(
        ["source", nome, "--empresa", "exemplo", "--limite", "2", "--dry-run", "--db", str(db)]
    )
    assert args.func(args) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] is True and len(out["vagas"]) == 2 and out["requisicoes"] == 1
    assert not db.exists()
