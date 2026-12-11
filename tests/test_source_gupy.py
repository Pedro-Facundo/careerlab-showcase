import copy
import json
from pathlib import Path

import pytest

from careerlab.cli import build_parser
from careerlab.domain.models import WorkMode
from careerlab.pipeline.ingestion import ingest_opportunities
from careerlab.sources.gupy import GupyError, GupySource, job_from_gupy
from careerlab.storage.sqlite import SQLiteOpportunityRepository

FIXTURE = Path(__file__).parent / "fixtures" / "gupy" / "pagina1.json"


def _page1() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _page2() -> dict:
    page = _page1()
    page["data"] = page["data"][:2]
    for i, item in enumerate(page["data"]):
        item["id"] = 900101 + i
        item["jobUrl"] = f"https://outra{i}.gupy.io/job/x{i}"
    page["pagination"]["offset"] = 3
    return page


class FakeApi:
    def __init__(self, pages):
        self.pages = pages
        self.urls: list[str] = []

    def __call__(self, url, timeout):
        self.urls.append(url)
        return copy.deepcopy(self.pages[len(self.urls) - 1])


def _source(api, **kwargs):
    kwargs.setdefault("sleep", lambda _s: None)
    return GupySource(fetcher=api, **kwargs)


def test_conversao_para_oportunidade() -> None:
    job = job_from_gupy(_page1()["data"][0])
    assert job.source == "gupy"
    assert job.external_id == "900001"
    assert job.title == "Analista de Teste 0"
    assert job.company == "Empresa Exemplo 0"
    assert job.location == "Sao Paulo, São Paulo"
    assert job.work_mode is WorkMode.REMOTE
    assert "<" not in job.description and "Item & outro" in job.description
    assert job.published_at is not None and job.published_at.tzinfo is not None
    assert job.url.startswith("https://empresa0.gupy.io/job/")


def test_paginacao_segue_offset_ate_o_total() -> None:
    api = FakeApi([_page1(), _page2()])
    jobs = list(_source(api, term="analista", limit=50).collect())
    assert len(jobs) == 5
    assert "offset=0" in api.urls[0] and "offset=3" in api.urls[1]
    assert "jobName=analista" in api.urls[0]


def test_filtros_cidade_estado_remoto_na_url() -> None:
    url = _source(FakeApi([]), term="dados", city="Bauru", state="São Paulo", remote=True).build_url(0, 10)
    assert "city=Bauru" in url and "workplaceType=remote" in url and "jobName=dados" in url
    assert "state=S%C3%A3o+Paulo" in url


def test_limite_de_vagas_interrompe_a_coleta() -> None:
    api = FakeApi([_page1(), _page2()])
    jobs = list(_source(api, limit=2).collect())
    assert len(jobs) == 2
    assert len(api.urls) == 1 and "limit=2" in api.urls[0]


def test_limite_de_requisicoes() -> None:
    page = _page1()
    page["pagination"]["total"] = 1000
    api = FakeApi([page] * 5)
    source = _source(api, limit=100, max_requests=2)
    assert len(list(source.collect())) == 6
    assert source.requests_made == 2


def test_intervalo_entre_requisicoes() -> None:
    page = _page1()
    page["pagination"]["total"] = 1000
    esperas: list[float] = []
    now = [100.0]
    source = GupySource(
        fetcher=FakeApi([page] * 3),
        limit=100,
        max_requests=3,
        min_interval=1.0,
        sleep=esperas.append,
        clock=lambda: now[0],
    )
    list(source.collect())
    assert esperas == [1.0, 1.0]


def test_erro_http_vira_gupy_error() -> None:
    def fetcher(url, timeout):
        raise GupyError("Gupy respondeu HTTP 503")

    with pytest.raises(GupyError, match="503"):
        list(GupySource(fetcher=fetcher, sleep=lambda _s: None).collect())


def test_resposta_invalida() -> None:
    with pytest.raises(GupyError):
        list(GupySource(fetcher=lambda u, t: {"x": 1}, sleep=lambda _s: None).collect())


def test_mesma_vaga_duas_vezes_vira_uma(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "c.db")
    repository.initialize()
    first = list(_source(FakeApi([_page1()]), limit=3).collect())
    second = list(_source(FakeApi([_page1()]), limit=3).collect())
    report = ingest_opportunities(repository, first + second)
    assert report.received == 6
    assert report.unique == 3
    assert len(repository.list_opportunities()) == 3


def test_cli_dry_run_nao_grava(tmp_path, monkeypatch, capsys) -> None:
    from careerlab import cli

    api = FakeApi([_page1()])
    import careerlab.sources.gupy as gupy

    monkeypatch.setattr(gupy, "_http_fetch", api)
    db = tmp_path / "x.db"
    args = build_parser().parse_args(
        ["source", "gupy", "--termo", "analista", "--limite", "3", "--intervalo", "0", "--dry-run", "--db", str(db)]
    )
    assert args.func(args) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] is True and len(out["vagas"]) == 3
    assert not db.exists()
