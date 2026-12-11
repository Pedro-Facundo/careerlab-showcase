"""Pacote de candidatura: perfil e vagas SINTÉTICOS, sem rede."""

from __future__ import annotations

import json
import sqlite3
import threading
import urllib.request
from datetime import date
from pathlib import Path

import pytest

from careerlab import cli
from careerlab.domain.models import (
    CandidateProfile,
    Education,
    EvidenceType,
    EvidenceVerification,
    Experience,
    JobOpportunity,
    Language,
    ProfessionalEvidence,
)
from careerlab.packaging import InvalidTransition, build_package_payload
from careerlab.storage.sqlite import SQLiteOpportunityRepository, opportunity_payload_hash
from careerlab.web.server import create_server

CONFIRMED = EvidenceVerification.USER_CONFIRMED


def _evidence(title, etype, competencies, verification=CONFIRMED, outcome="Resultado sintético."):
    return ProfessionalEvidence(
        title=title, evidence_type=etype, competencies=competencies,
        context="Contexto sintético.", action="Ação sintética.", outcome=outcome,
        verification=verification,
    )


def _profile() -> CandidateProfile:
    return CandidateProfile(
        headline="Analista sintético de implantação",
        skills=("Python", "SQL", "Treinamento de clientes"),
        experiences=(
            Experience(company="Empresa A", title="Assistente", start_period="2018-01",
                       end_period="2019-12", summary="Atendimento geral.", skills=("Excel",)),
            Experience(company="Empresa B", title="Analista de Implantação",
                       start_date=date(2021, 3, 1), summary="Implantação de sistemas.",
                       skills=("SQL", "Treinamento de clientes")),
        ),
        education=(Education(institution="Instituição Sintética", course="Sistemas", level="graduação"),),
        languages=(Language("Português", "nativo"),),
        evidence=(
            _evidence("Painel de vendas", EvidenceType.PERSONAL_PROJECT, ("Power BI",)),
            _evidence("Automação interna", EvidenceType.WORK_PROJECT, ("Python",)),
            _evidence("Kubernetes em produção", EvidenceType.WORK_EXPERIENCE, ("Kubernetes",),
                      verification=EvidenceVerification.UNVERIFIED),
        ),
    )


def _job(**kw) -> JobOpportunity:
    base = dict(
        source="fixture", external_id="v1", title="Analista de Implantação",
        company="Empresa Sintética", description="Descrição sintética.",
        required_skills=("SQL", "Treinamento de clientes", "Java"),
        preferred_skills=("Power BI", "Kubernetes"),
    )
    base.update(kw)
    return JobOpportunity(**base)


def _build(profile=None, job=None):
    profile, job = profile or _profile(), job or _job()
    return build_package_payload(
        profile, job, fingerprint="f" * 64, profile_hash="p" * 64,
        opportunity_hash=opportunity_payload_hash(job)[0],
    )


def _all_text(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def test_nao_inventa_fato_nem_habilidade() -> None:
    payload = _build()
    text = _all_text(payload["resume"]) + payload["cover_letter"]["text"] + _all_text(payload["answers"])
    # Java e Kubernetes (evidência não verificada) não podem virar afirmação.
    assert "Java" not in text and "Kubernetes" not in text
    names = {c["name"] for c in payload["resume"]["competencias"]}
    assert names == {"Python", "SQL", "Treinamento de clientes"}
    assert any("não verificada" in w for w in payload["warnings"])


def test_projeto_pessoal_nao_vira_experiencia_formal() -> None:
    payload = _build()
    formal = _all_text(payload["resume"]["experiencia_formal"])
    assert "Painel de vendas" not in formal
    assert [p["title"] for p in payload["resume"]["projetos_pessoais"]] == ["Painel de vendas"]
    assert "não é experiência formal" in _all_text(payload["keywords"]["covered"])
    assert "fora de experiência formal" in payload["cover_letter"]["text"]
    # Perfil só com projeto pessoal: vaga pede anos e o aviso aparece.
    only_personal = CandidateProfile(
        headline="Sintético",
        evidence=(_evidence("Painel", EvidenceType.PERSONAL_PROJECT, ("SQL",)),),
    )
    payload = _build(only_personal, _job(min_years_experience=3))
    assert payload["resume"]["experiencia_formal"] == []
    assert any("projeto pessoal não supre" in w for w in payload["warnings"])


def test_palavras_que_faltam_e_nota_ats() -> None:
    payload = _build()
    missing = [m["keyword"] for m in payload["keywords"]["missing"]]
    covered = [c["keyword"] for c in payload["keywords"]["covered"]]
    assert missing == ["Java", "Kubernetes"]
    assert covered == ["SQL", "Treinamento de clientes", "Power BI"]
    ats = payload["keywords"]["ats"]
    assert (ats["covered"], ats["total"], ats["required_covered"], ats["required_total"]) == (3, 5, 2, 3)
    assert ats["percent"] == 60.0
    assert any("Java" in w for w in payload["warnings"])


def test_reordena_experiencias_pela_vaga_e_destaca() -> None:
    exps = _build()["resume"]["experiencia_formal"]
    assert [e["company"] for e in exps] == ["Empresa B", "Empresa A"]
    assert exps[0]["highlight"] == ["SQL", "Treinamento de clientes"]
    assert exps[0]["source"] == "experiences[1]"
    assert exps[1]["period"] == "2018-01 a 2019-12"
    assert "término não informado" in exps[0]["period"]  # nunca inventa data de fim


def test_campo_sem_fato_vira_preencher() -> None:
    payload = _build()
    answers = {a["question"]: a["answer"] for a in payload["answers"]}
    assert answers["Qual a sua pretensão salarial?"] == "[preencher]"
    assert answers["Tem disponibilidade para viagens?"] == "[preencher]"
    assert answers["Quais idiomas você fala?"] == "Português (nativo)."
    assert "[preencher]" in payload["cover_letter"]["text"]  # nome na assinatura
    assert payload["pending_fields"] >= 4
    empty = _build(CandidateProfile(headline=""), _job(required_skills=(), preferred_skills=()))
    assert empty["keywords"]["ats"]["percent"] is None
    assert empty["pending_fields"] > payload["pending_fields"] - 1


def test_build_deterministico() -> None:
    profile, job = _profile(), _job()
    assert _build(profile, job) == _build(profile, job)


@pytest.fixture()
def repo(tmp_path: Path) -> SQLiteOpportunityRepository:
    repository = SQLiteOpportunityRepository(tmp_path / "pkg.db")
    repository.initialize()
    return repository


def _seed(repo, job=None):
    repo.store_profile(_profile())
    return repo.upsert_opportunity(job or _job())


def _run(db: Path, *argv: str) -> int:
    args = cli.build_parser().parse_args([*argv, "--db", str(db)])
    return args.func(args)


def test_build_idempotente_e_nova_versao_quando_muda(repo, capsys) -> None:
    fp = _seed(repo)
    db = repo.database_path
    assert _run(db, "package", "build", "--vaga", fp) == 0
    assert _run(db, "package", "build", "--vaga", fp) == 0
    out = capsys.readouterr().out
    assert "Pacote criado" in out and "já existia" in out
    assert len(repo.list_packages(fp)) == 1
    # Perfil mudou: novo conteúdo, nova versão; a anterior fica intacta.
    repo.store_profile(CandidateProfile(headline="Outro", skills=("SQL",)))
    _run(db, "package", "build", "--vaga", fp)
    packages = repo.list_packages(fp)
    assert [p.version for p in packages] == [1, 2]
    assert packages[0].payload["resume"]["headline"] == "Analista sintético de implantação"


def test_fluxo_de_status(repo, capsys) -> None:
    fp = _seed(repo)
    db = repo.database_path
    _run(db, "package", "build", "--vaga", fp)
    assert repo.get_latest_package(fp).status == "rascunho"
    with pytest.raises(SystemExit):  # não aprova rascunho
        _run(db, "package", "approve", "--vaga", fp)
    _run(db, "package", "submit", "--vaga", fp)
    _run(db, "package", "approve", "--vaga", fp)
    _run(db, "package", "sent", "--vaga", fp, "--motivo", "enviei pelo site")
    record = repo.get_latest_package(fp)
    assert record.status == "enviado_manual"
    assert [e["to_status"] for e in record.events] == [
        "rascunho", "aguardando_aprovacao", "aprovado", "enviado_manual"]
    with pytest.raises(SystemExit):  # status final
        _run(db, "package", "discard", "--vaga", fp)
    with pytest.raises(InvalidTransition):
        repo.transition_package(record.id, "aprovado")


def test_descartar_e_prefixo_e_show(repo, capsys) -> None:
    fp = _seed(repo)
    db = repo.database_path
    _run(db, "package", "build", "--vaga", fp[:12])
    capsys.readouterr()
    _run(db, "package", "show", "--vaga", fp)
    text = capsys.readouterr().out
    assert "Faltam: Java, Kubernetes" in text and "Painel de vendas" in text
    _run(db, "package", "show", "--vaga", fp, "--json")
    assert json.loads(capsys.readouterr().out)["status"] == "rascunho"
    _run(db, "package", "discard", "--vaga", fp, "--motivo", "não quero")
    assert repo.get_latest_package(fp).status == "descartado"
    with pytest.raises(SystemExit):
        _run(db, "package", "build", "--vaga", "0" * 64)


def test_build_exige_perfil(repo) -> None:
    fp = repo.upsert_opportunity(_job())
    with pytest.raises(SystemExit):
        _run(repo.database_path, "package", "build", "--vaga", fp)


def test_migracao_v3_para_v4_e_aditiva(tmp_path: Path) -> None:
    path = tmp_path / "v3.db"
    repository = SQLiteOpportunityRepository(path)
    repository.initialize()
    fp = repository.upsert_opportunity(_job())
    with sqlite3.connect(path) as c:
        c.execute("DROP TABLE application_package_events")
        c.execute("DROP TABLE application_packages")
        c.execute("PRAGMA user_version = 3")
    repository.initialize()
    assert repository.schema_version() == 4
    assert repository.get_opportunity(fp) is not None
    assert repository.list_packages(fp) == []


def test_pagina_web_somente_leitura(repo) -> None:
    fp = _seed(repo)
    _run(repo.database_path, "package", "build", "--vaga", fp)
    server = create_server(repo.database_path, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        body = urllib.request.urlopen(f"{base}/pacote/{fp}", timeout=5).read().decode()
        assert "Pacote de candidatura" in body and "Faltam:" in body and "<form" not in body
        assert "[preencher]" in body
        body = urllib.request.urlopen(f"{base}/pacote/{'a' * 64}", timeout=5).read().decode()
        assert "Nenhum pacote" in body
        req = urllib.request.Request(f"{base}/pacote/{fp}", data=b"x", method="POST")
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req, timeout=5)
        assert err.value.code == 405
    finally:
        server.shutdown()
        server.server_close()
