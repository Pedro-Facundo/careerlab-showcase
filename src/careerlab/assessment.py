"""Duas notas separadas, calculadas na leitura: aderência e potencial.

- Aderência: quanto a pessoa já atende hoje (resultado do matching, v1.2).
- Potencial: quanto pode atender com experiência aproveitável ou transição
  (resultado do eixo de transição).

As notas nunca são somadas nem misturadas. Nada aqui grava no banco e nada
cria dado novo: só reapresenta o que os motores já produziram, com explicação
em texto de cada parte. Os limiares são parametrizados em `AssessmentConfig`
com padrão conservador; a decisão final sobre eles é do dono.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Rótulos em português das partes de cada nota (chaves dos motores).
FIT_PARTS = {
    "required_skills": "Habilidades obrigatórias",
    "preferred_skills": "Habilidades desejáveis",
    "role": "Cargo",
    "location": "Localização",
    "work_mode": "Modelo de trabalho",
    "seniority": "Senioridade",
    "languages": "Idiomas",
}
POTENTIAL_PARTS = {
    "skill_bridge": "Ponte de competências",
    "role_bridge": "Ponte de cargo",
    "direction": "Direção de carreira declarada",
}
CEILING_TEXT = {
    "personal_project_only": "só há projeto pessoal como evidência; ele não vale como experiência formal",
    "no_structured_skill_bridge": "não há ponte estruturada entre as competências e os requisitos",
    "outside_declared_direction": "o cargo está fora da direção de carreira declarada",
    "formal_experience_not_supported": "a experiência formal exigida não está comprovada",
    "language_requirement_unmet": "exigência de idioma não atendida",
}
FIT_BAND_TEXT = {
    "excellent": "atende muito bem hoje",
    "strong": "atende bem hoje",
    "review": "atende em parte hoje; vale revisão humana",
    "low": "atende pouco hoje",
    "eliminated": "eliminada por requisito eliminatório",
}
POTENTIAL_BAND_TEXT = {
    "supported": "potencial sustentado por evidências transferíveis",
    "review": "potencial plausível, mas pede revisão humana",
    "weak": "potencial fraco ou sem evidência transferível",
    "unknown": "potencial não avaliável com os dados atuais",
}


@dataclass(frozen=True, slots=True)
class AssessmentConfig:
    """Parâmetros de apresentação. Padrões conservadores, sujeitos à decisão do dono.

    Não alteram nenhuma nota dos motores; só decidem quando o resumo chama
    atenção para o caso "potencial sem aderência".
    """

    # Aderência abaixo deste valor é tratada como "não atende hoje" no resumo.
    low_fit_below: float = 55.0
    # Potencial só é destacado no resumo se a faixa estiver neste conjunto.
    highlight_potential_bands: tuple[str, ...] = ("supported",)


@dataclass(frozen=True, slots=True)
class PartExplanation:
    key: str
    label: str
    points: float
    text: str


@dataclass(frozen=True, slots=True)
class AxisAssessment:
    available: bool
    score: float | None
    band: str | None
    algorithm_version: str | None
    headline: str
    parts: tuple[PartExplanation, ...] = ()
    details: tuple[tuple[str, tuple[str, ...]], ...] = ()


@dataclass(frozen=True, slots=True)
class DualAssessment:
    adherence: AxisAssessment
    potential: AxisAssessment
    summary: str = ""
    notes: tuple[str, ...] = field(default_factory=tuple)


def _points(value: Any) -> float:
    return float(value)


def _fit_part_text(key: str, points: float, match: dict[str, Any]) -> str:
    base = f"{points:.1f} de 100"
    if key == "required_skills":
        matched, missing = match.get("matched_skills") or [], match.get("missing_skills") or []
        extra = []
        if matched:
            extra.append("atendidas: " + ", ".join(matched))
        if missing:
            extra.append("faltando: " + ", ".join(missing))
        return base + (" (" + "; ".join(extra) + ")" if extra else "")
    return base


def explain_adherence(match: dict[str, Any] | None, band: str | None) -> AxisAssessment:
    if match is None:
        return AxisAssessment(False, None, None, None, "Sem aderência registrada e sem perfil para calcular.")
    parts = tuple(
        PartExplanation(k, FIT_PARTS.get(k, k), _points(v), _fit_part_text(k, _points(v), match))
        for k, v in (match.get("dimension_scores") or [])
    )
    desc = FIT_BAND_TEXT.get(band or "", band or "")
    score = _points(match["total_score"])
    details = (
        ("Habilidades que casam", tuple(match.get("matched_skills") or ())),
        ("Habilidades faltando", tuple(match.get("missing_skills") or ())),
        ("Motivos", tuple(match.get("reasons") or ())),
    )
    if match.get("eliminated"):
        details += (("Eliminada por", tuple(match.get("elimination_reasons") or ())),)
    return AxisAssessment(
        True, score, band, match.get("algorithm_version"),
        f"Aderência {score:.1f}: {desc}. Mede só o que a pessoa já atende hoje.",
        parts, details,
    )


def explain_potential(transition: dict[str, Any] | None) -> AxisAssessment:
    if transition is None:
        return AxisAssessment(False, None, None, None, "Sem potencial registrado e sem perfil para calcular.")
    band = transition.get("band")
    score = transition.get("score")
    parts = tuple(
        PartExplanation(k, POTENTIAL_PARTS.get(k, k), _points(v), f"{_points(v):.1f} de 100")
        for k, v in (transition.get("dimension_scores") or [])
    )
    desc = POTENTIAL_BAND_TEXT.get(band or "", band or "")
    prefix = "Potencial " + ("-" if score is None else f"{score:.1f}")
    ceilings = tuple(CEILING_TEXT.get(c, c) for c in (transition.get("ceiling_reasons") or ()))
    evidence = tuple(
        f"{x.get('title')} ({x.get('verification')})" for x in transition.get("supporting_evidence") or ()
    )
    details = (
        ("Competências que casam", tuple(transition.get("matched_competencies") or ())),
        ("Requisitos sem ponte", tuple(transition.get("unmatched_required_skills") or ())),
        ("Evidências usadas", evidence),
        ("Limites aplicados", ceilings),
        ("Restrições sem resolução", tuple(transition.get("unresolved_constraints") or ())),
        ("Motivos", tuple(transition.get("reasons") or ())),
    )
    return AxisAssessment(
        True, None if score is None else float(score), band, transition.get("algorithm_version"),
        f"{prefix}: {desc}. Mede o que a pessoa poderia atender com experiência aproveitável; "
        "não conta como requisito atendido.",
        parts, details,
    )


def build_assessment(
    match: dict[str, Any] | None,
    match_band: str | None,
    transition: dict[str, Any] | None,
    config: AssessmentConfig | None = None,
) -> DualAssessment:
    """Monta as duas notas separadas a partir dos resultados dos motores."""
    config = config or AssessmentConfig()
    adherence = explain_adherence(match, match_band)
    potential = explain_potential(transition)
    notes: list[str] = []
    summary = ""
    if adherence.available and potential.available:
        low_fit = (adherence.score or 0) < config.low_fit_below or match_band == "eliminated"
        if low_fit and potential.band in config.highlight_potential_bands:
            summary = "Não atende hoje, mas há potencial de transição sustentado: aposta, não requisito atendido."
        elif low_fit:
            summary = "Não atende hoje e o potencial não compensa com as evidências atuais."
        else:
            summary = "Atende hoje; o potencial é informação adicional e não altera a aderência."
    if potential.available and potential.band == "unknown":
        notes.append("Potencial desconhecido não é potencial zero: faltam dados.")
    return DualAssessment(adherence, potential, summary, tuple(notes))
