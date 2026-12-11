from __future__ import annotations

from careerlab.assessment import AssessmentConfig, build_assessment

MATCH = {
    "total_score": 40.0,
    "matched_skills": ["Python"],
    "missing_skills": ["Spark"],
    "reasons": ["motivo sintético"],
    "algorithm_version": "matching-v1.2",
    "dimension_scores": [["required_skills", 30.0], ["role", 50.0]],
    "eliminated": False,
}
TRANS = {
    "score": 72.0,
    "band": "supported",
    "algorithm_version": "transition-v0.2",
    "dimension_scores": [["skill_bridge", 80.0], ["direction", 60.0]],
    "matched_competencies": ["Treinamento"],
    "ceiling_reasons": ["personal_project_only"],
    "supporting_evidence": [{"title": "Fluxo", "verification": "source_supported"}],
}


def test_duas_notas_separadas_nao_se_misturam() -> None:
    a = build_assessment(MATCH, "low", TRANS)
    assert a.adherence.score == 40.0 and a.potential.score == 72.0
    assert [p.label for p in a.adherence.parts] == ["Habilidades obrigatórias", "Cargo"]
    assert [p.label for p in a.potential.parts] == ["Ponte de competências", "Direção de carreira declarada"]
    assert "faltando: Spark" in a.adherence.parts[0].text
    assert "projeto pessoal" in a.potential.details[3][1][0]
    assert "não conta como requisito atendido" in a.potential.headline
    assert "aposta" in a.summary


def test_limiar_parametrizado() -> None:
    cfg = AssessmentConfig(low_fit_below=30.0)
    assert "Atende hoje" in build_assessment(MATCH, "low", TRANS, cfg).summary
    cfg = AssessmentConfig(highlight_potential_bands=("supported", "review"))
    t = {**TRANS, "band": "review"}
    assert "aposta" in build_assessment(MATCH, "low", t, cfg).summary
    assert "não compensa" in build_assessment(MATCH, "low", t).summary


def test_eliminada_e_desconhecido() -> None:
    m = {**MATCH, "total_score": 0.0, "eliminated": True, "elimination_reasons": ["x"]}
    a = build_assessment(m, "eliminated", {"band": "unknown", "score": None})
    assert dict(a.adherence.details)["Eliminada por"] == ("x",)
    assert a.potential.score is None and a.notes


def test_ausentes_nao_inventam_dados() -> None:
    a = build_assessment(None, None, None)
    assert not a.adherence.available and not a.potential.available and a.summary == ""
