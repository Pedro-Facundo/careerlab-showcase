import sqlite3

from careerlab.domain.models import JobOpportunity
from careerlab.pipeline.duplicates import (
    DUPLICADA,
    POSSIVEL_REPETIDA,
    RULE_CONTEUDO,
    RULE_URL,
    compare_opportunities,
    url_match_key,
)
from careerlab.pipeline.ingestion import ingest_opportunities
from careerlab.storage.sqlite import SQLiteOpportunityRepository


def vaga(**kw) -> JobOpportunity:
    base = dict(
        source="portal-a",
        external_id="A-1",
        title="Analista de Dados",
        company="Empresa Exemplo",
        description="Analisar dados de vendas.",
        location="Bauru, SP",
    )
    base.update(kw)
    return JobOpportunity(**base)


def repo(tmp_path) -> SQLiteOpportunityRepository:
    repository = SQLiteOpportunityRepository(tmp_path / "t.db")
    repository.initialize()
    return repository


def test_url_com_rastreio_e_www_tem_mesma_chave() -> None:
    a = url_match_key("https://www.Exemplo.com/vaga/1/?utm_source=x&b=2&a=1&trk=abc#topo")
    b = url_match_key("https://exemplo.com/vaga/1?a=1&b=2&gclid=zz")
    assert a == b != ""


def test_url_raiz_nao_e_evidencia() -> None:
    assert url_match_key("https://exemplo.com/") == ""
    assert compare_opportunities(
        vaga(url="https://exemplo.com/", title="X1"), vaga(url="https://exemplo.com", title="Y2")
    ) is None


def test_mesma_vaga_em_fontes_diferentes_por_conteudo_e_forte() -> None:
    a = vaga()
    b = vaga(source="portal-b", external_id="B-9", title="ANALISTA de dádos".replace("á", "a"),
             company="empresa exemplo", location="bauru sp")
    ev = compare_opportunities(a, b)
    assert ev is not None and ev.relation == DUPLICADA and ev.rule == RULE_CONTEUDO


def test_republicacao_com_data_nova_e_id_novo_e_forte() -> None:
    from datetime import datetime, timezone

    a = vaga(published_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
    b = vaga(external_id="A-77", published_at=datetime(2026, 3, 1, tzinfo=timezone.utc))
    ev = compare_opportunities(a, b)
    assert ev is not None and ev.relation == DUPLICADA


def test_url_equivalente_e_forte_mesmo_com_conteudo_diferente() -> None:
    a = vaga(url="https://x.com/v/1?utm_campaign=a")
    b = vaga(source="b", external_id="9", title="Outro", description="Outra",
             url="https://www.x.com/v/1/?ref=feed")
    ev = compare_opportunities(a, b)
    assert ev is not None and ev.rule == RULE_URL and ev.relation == DUPLICADA


def test_descricao_diferente_e_apenas_possivel() -> None:
    ev = compare_opportunities(vaga(), vaga(source="b", external_id="2", description="Texto novo"))
    assert ev is not None and ev.relation == POSSIVEL_REPETIDA


def test_local_diferente_ou_empresa_diferente_nao_liga() -> None:
    assert compare_opportunities(vaga(), vaga(external_id="2", location="Recife, PE")) is None
    assert compare_opportunities(vaga(), vaga(external_id="2", company="Outra")) is None
    assert compare_opportunities(vaga(), vaga(external_id="2", title="Gerente")) is None


def test_ingestao_registra_vinculos_sem_apagar_vagas(tmp_path) -> None:
    repository = repo(tmp_path)
    original = vaga()
    forte = vaga(source="portal-b", external_id="B-1")
    duvidosa = vaga(source="portal-c", external_id="C-1", description="Descrição bem diferente")
    outra = vaga(external_id="Z", title="Gerente Comercial")

    report = ingest_opportunities(repository, [original, forte, duvidosa, outra])

    assert len(repository.list_opportunities()) == 4
    assert report.duplicates == 1
    # a duvidosa tem 2 vínculos possíveis (com a original e com a forte)
    assert report.possible_duplicates == 2
    links = repository.list_opportunity_links()
    assert {link.relation for link in links} == {DUPLICADA, POSSIVEL_REPETIDA}
    assert all(link.evidence for link in links)
    assert repository.list_opportunity_links(relation=DUPLICADA)[0].rule == RULE_CONTEUDO


def test_reingestao_e_idempotente_para_vinculos(tmp_path) -> None:
    repository = repo(tmp_path)
    jobs = [vaga(), vaga(source="b", external_id="B")]
    ingest_opportunities(repository, jobs)
    first = len(repository.list_opportunity_links())
    ingest_opportunities(repository, jobs)
    assert len(repository.list_opportunity_links()) == first == 1


def test_migracao_v2_para_v3_e_aditiva(tmp_path) -> None:
    path = tmp_path / "old.db"
    repository = SQLiteOpportunityRepository(path)
    repository.initialize()
    fingerprint = repository.upsert_opportunity(vaga())
    with sqlite3.connect(path) as c:
        c.execute("DROP TABLE opportunity_links")
        c.execute("PRAGMA user_version = 2")
    repository.initialize()
    assert repository.schema_version() == 4
    assert repository.get_opportunity(fingerprint) is not None
    assert repository.list_opportunity_links() == []
