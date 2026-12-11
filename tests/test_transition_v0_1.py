from __future__ import annotations

import json
from pathlib import Path

import pytest

from careerlab.io.serialization import job_from_dict, profile_from_dict
from careerlab.transition import TransitionBand, evaluate_transition_potential_v0_1


FIXTURE = Path(__file__).parent / "fixtures" / "transition_v0_1_contract.json"


def _cases() -> list[dict]:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return payload["cases"]


@pytest.mark.parametrize("case", _cases(), ids=lambda case: case["id"])
def test_transition_v0_1_respects_frozen_contract(case: dict) -> None:
    profile = profile_from_dict(case["profile"])
    job = job_from_dict(case["job"])

    result = evaluate_transition_potential_v0_1(profile, job)
    expected = case["expected"]

    assert result.algorithm_version == "transition-v0.1"
    assert result.band is TransitionBand(expected["band"])

    if "score" in expected:
        assert result.score == expected["score"]

    if "required_ceiling_reason" in expected:
        assert expected["required_ceiling_reason"] in result.ceiling_reasons

    if "required_ceiling_reasons" in expected:
        assert set(expected["required_ceiling_reasons"]) <= set(result.ceiling_reasons)

    if "ceiling_reasons" in expected:
        assert tuple(expected["ceiling_reasons"]) == result.ceiling_reasons

    if "unmatched_required_skills" in expected:
        assert tuple(expected["unmatched_required_skills"]) == result.unmatched_required_skills

    if "min_distinct_competencies" in expected:
        assert len(set(result.matched_competencies)) >= expected["min_distinct_competencies"]

    if "distinct_matched_competencies" in expected:
        assert len(set(result.matched_competencies)) == expected["distinct_matched_competencies"]

    if "ignored_verification" in expected:
        assert any(item.reason == "unverified" for item in result.ignored_evidence)

    if "best_signal_verification" in expected:
        assert any(
            item.verification.value == expected["best_signal_verification"]
            for item in result.supporting_evidence
        )


def test_transition_v0_1_is_deterministic() -> None:
    case = _cases()[0]
    profile = profile_from_dict(case["profile"])
    job = job_from_dict(case["job"])

    first = evaluate_transition_potential_v0_1(profile, job)
    second = evaluate_transition_potential_v0_1(profile, job)

    assert first == second


def test_transition_v0_1_keeps_personal_project_below_supported() -> None:
    case = next(case for case in _cases() if case["id"] == "personal_project_ceiling_review")
    result = evaluate_transition_potential_v0_1(
        profile_from_dict(case["profile"]),
        job_from_dict(case["job"]),
    )

    assert result.band is TransitionBand.REVIEW
    assert "personal_project_only" in result.ceiling_reasons
    assert all(
        item.evidence_type.value == "personal_project"
        for item in result.supporting_evidence
    )


def test_transition_v0_1_deduplicates_same_competency_by_best_signal() -> None:
    case = next(case for case in _cases() if case["id"] == "redundant_competency_counts_once")
    result = evaluate_transition_potential_v0_1(
        profile_from_dict(case["profile"]),
        job_from_dict(case["job"]),
    )

    assert result.matched_competencies == ("Implementation",)
    assert len(result.supporting_evidence) == 1
    assert result.supporting_evidence[0].verification.value == "observed"
    assert sum(
        item.reason == "weaker_duplicate_competency"
        for item in result.ignored_evidence
    ) == 2


def test_transition_v0_1_does_not_hide_required_skill_gaps() -> None:
    case = next(case for case in _cases() if case["id"] == "specialized_domain_gap_weak")
    result = evaluate_transition_potential_v0_1(
        profile_from_dict(case["profile"]),
        job_from_dict(case["job"]),
    )

    assert result.band is TransitionBand.WEAK
    assert result.matched_competencies == ()
    assert result.unmatched_required_skills == ("HPLC", "Chromatography")
    assert "no_structured_skill_bridge" in result.ceiling_reasons


def test_transition_v0_1_language_gap_is_visible_and_caps_supported() -> None:
    case = next(case for case in _cases() if case["id"] == "language_gap_caps_review")
    result = evaluate_transition_potential_v0_1(
        profile_from_dict(case["profile"]),
        job_from_dict(case["job"]),
    )

    assert result.band is TransitionBand.REVIEW
    assert "language_requirement_unmet" in result.ceiling_reasons
    assert any(
        constraint.startswith("language_requirement_unmet:English:advanced")
        for constraint in result.unresolved_constraints
    )


def test_transition_result_score_dimensions_stay_bounded() -> None:
    for case in _cases():
        result = evaluate_transition_potential_v0_1(
            profile_from_dict(case["profile"]),
            job_from_dict(case["job"]),
        )
        if result.score is not None:
            assert 0 <= result.score <= 100
        assert all(0 <= value <= 100 for _, value in result.dimension_scores)
