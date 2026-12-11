from __future__ import annotations

import hashlib
import logging
import sqlite3
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from careerlab.domain.models import (
    CandidateProfile,
    EvidenceType,
    EvidenceVerification,
    JobOpportunity,
    OpportunityDecision,
    OpportunityStatus,
    ProfessionalEvidence,
    RolePreference,
    RolePreferenceTier,
)
from careerlab.io.serialization import to_dict
from careerlab.matching.v1_2 import score_opportunity_v1_2
from careerlab.storage.sqlite import SQLiteOpportunityRepository
from careerlab.transition import evaluate_transition_potential_v0_2
from careerlab.web.data import DataUnavailable, load_overview, open_readonly
from careerlab.web.server import create_server

SEGREDO = "SEGREDO-PESSOAL-XYZ"


def _profile() -> CandidateProfile:
    return CandidateProfile(
        headline="Perfil sintético",
        skills=("Python", "Treinamento de clientes"),
        target_roles=("Analista de Implantação",),
        role_preferences=(RolePreference("Analista de Implantação", RolePreferenceTier.PRIMARY),),
        evidence=(
            ProfessionalEvidence(
                title="Implantação de fluxo",
                evidence_type=EvidenceType.WORK_PROJECT,
                competencies=("Treinamento de clientes",),
                transferable_to=("Analista de Implantação",),
                verification=EvidenceVerification.SOURCE_SUPPORTED,
            ),
        ),
    )


def _job(external_id: str, title: str, skills=("Treinamento de clientes",)) -> JobOpportunity:
    return JobOpportunity(
        source="fixture",
        external_id=external_id,
        title=title,
        company="Empresa Sintética",
        description=f"Descrição <script>alert(1)</script> {SEGREDO}",
        required_skills=skills,
        url="https://exemplo.invalid/vaga",
        min_years_experience=3 if external_id == "1" else None,
    )


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "fixture.db"
    repo = SQLiteOpportunityRepository(path)
    repo.initialize()
    profile = _profile()
    repo.store_profile(profile)
    for ext, title, skills in (
        ("1", "Analista de Implantação", ("Treinamento de clientes",)),
        ("2", "Engenheiro de Dados", ("Spark", "Kafka")),
        ("3", "Analista Decidida", ("Treinamento de clientes",)),
    ):
        job = _job(ext, title, skills)
        fp = repo.upsert_opportunity(job)
        repo.record_match_result(fp, score_opportunity_v1_2(profile, job))
    fp3 = [f for f, j in repo.list_opportunities() if j.external_id == "3"][0]
    repo.record_decision(OpportunityDecision(fp3, OpportunityStatus.APPROVED, "ok"))
    return path


@pytest.fixture()
def base_url(db: Path):
    server = create_server(db, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _get(url: str):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), e.headers


def _fingerprints(db: Path) -> dict[str, str]:
    repo = SQLiteOpportunityRepository(db)
    return {j.title: f for f, j in repo.list_opportunities()}


def test_lista_mostra_vagas_e_revisao(base_url: str) -> None:
    status, body, headers = _get(base_url + "/")
    assert status == 200
    assert "Analista de Implantação" in body and "Engenheiro de Dados" in body
    assert "Precisa da sua revisão" in body
    _, so_revisao, _ = _get(base_url + "/?review=1")
    assert "Analista de Implantação" in so_revisao and "Engenheiro de Dados" not in so_revisao
    assert headers["Cache-Control"] == "no-store"
    assert "default-src 'none'" in headers["Content-Security-Policy"]


def test_filtros(base_url: str) -> None:
    _, body, _ = _get(base_url + "/?q=engenheiro")
    assert "Engenheiro de Dados" in body and "Analista de Implantação" not in body
    _, body, _ = _get(base_url + "/?q=nao-existe")
    assert "Nenhuma vaga corresponde" in body
    _, body, _ = _get(base_url + "/?source=outra")
    assert "Nenhuma vaga corresponde" in body


def test_decidida_nao_pede_revisao(base_url: str, db: Path) -> None:
    fp = _fingerprints(db)["Analista Decidida"]
    status, body, _ = _get(f"{base_url}/vaga/{fp}")
    assert status == 200
    assert "Precisa da sua revisão" not in body
    assert "approved" in body


def test_detalhe_partes_da_nota_e_transicao_calculada_em_memoria(base_url: str, db: Path) -> None:
    fp = _fingerprints(db)["Analista de Implantação"]
    status, body, _ = _get(f"{base_url}/vaga/{fp}")
    assert status == 200
    assert "Parte da nota" in body
    assert "Potencial (transição)" in body and "transition-v0.2" in body
    assert "Aderência (atende hoje)" in body
    assert "não foi registrado" in body
    # descrição escapada
    assert "<script>alert(1)</script>" not in body and "&lt;script&gt;" in body
    # nada foi gravado em axis_results
    with sqlite3.connect(db) as c:
        assert c.execute("SELECT COUNT(*) FROM axis_results").fetchone()[0] == 0


def test_transicao_registrada_e_exibida(db: Path, base_url: str) -> None:
    repo = SQLiteOpportunityRepository(db)
    profile = _profile()
    ph = repo.store_profile(profile)
    job = _job("2", "Engenheiro de Dados", ("Spark", "Kafka"))
    fp = repo.upsert_opportunity(job)
    result = evaluate_transition_potential_v0_2(profile, job)
    repo.record_axis_result(
        axis="transition_potential", algorithm_version=result.algorithm_version,
        profile_hash=ph, opportunity_fingerprint=fp, opportunity=job, payload=to_dict(result),
    )
    _, body, _ = _get(f"{base_url}/vaga/{fp}")
    assert result.band.value in body
    assert "não foi registrado" not in body


def test_vaga_inexistente_e_rota_invalida(base_url: str) -> None:
    assert _get(base_url + "/vaga/" + "a" * 64)[0] == 404
    assert _get(base_url + "/vaga/../etc/passwd")[0] == 404
    assert _get(base_url + "/qualquer")[0] == 404


def test_somente_leitura_metodos_de_escrita_negados(base_url: str, db: Path) -> None:
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    for method in ("POST", "PUT", "DELETE"):
        req = urllib.request.Request(base_url + "/", data=b"x=1", method=method)
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(req, timeout=5)
        assert exc.value.code == 405
    _get(base_url + "/")
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before


def test_conexao_readonly_rejeita_escrita(db: Path) -> None:
    conn = open_readonly(db)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM opportunities")
    conn.close()


def test_so_loopback() -> None:
    with pytest.raises(ValueError):
        create_server(Path("x.db"), "0.0.0.0", 0)
    with pytest.raises(ValueError):
        create_server(Path("x.db"), "192.168.0.10", 0)


def test_banco_ausente_mostra_erro_sem_caminho(tmp_path: Path) -> None:
    server = create_server(tmp_path / "secreto" / "nao-existe.db", "127.0.0.1", 0)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        status, body, _ = _get(f"http://127.0.0.1:{server.server_address[1]}/")
    finally:
        server.shutdown()
        server.server_close()
    assert status == 503
    assert "não encontrado" in body and "secreto" not in body


def test_schema_incompativel(tmp_path: Path) -> None:
    path = tmp_path / "v1.db"
    with sqlite3.connect(path) as c:
        c.execute("PRAGMA user_version = 1")
    with pytest.raises(DataUnavailable):
        load_overview(path)


def test_banco_vazio_e_dados_desatualizados(tmp_path: Path, db: Path) -> None:
    empty = tmp_path / "vazio.db"
    SQLiteOpportunityRepository(empty).initialize()
    ov = load_overview(empty)
    assert ov.total == 0 and not ov.stale
    future = datetime.now(timezone.utc) + timedelta(days=30)
    assert load_overview(db, now=future).stale
    assert not load_overview(db).stale


def test_logs_sem_dados_pessoais(base_url: str, db: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="careerlab.web")
    fp = _fingerprints(db)["Analista de Implantação"]
    _get(f"{base_url}/vaga/{fp}?q={SEGREDO}")
    _get(f"{base_url}/?q={SEGREDO}")
    texto = caplog.text
    assert SEGREDO not in texto and fp not in texto and "Empresa" not in texto
