from __future__ import annotations

import json
from pathlib import Path

from careerlab.io.serialization import job_from_dict, profile_from_dict
from careerlab.transition import (
    ALGORITHM_VERSION,
    V0_2_ALGORITHM_VERSION,
    evaluate_transition_potential_v0_1,
    evaluate_transition_potential_v0_2,
)


FIXTURES = Path(__file__).parent / "fixtures"
V0_2_FIXTURE = FIXTURES / "transition_v0_2_contract.json"
V0_1_FIXTURE = FIXTURES / "transition_v0_1_contract.json"


def _load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def _result(case: dict):
    return evaluate_transition_potential_v0_2(
        profile_from_dict(case["profile"]),
        job_from_dict(case["job"]),
    )


def test_exports_preserve_v0_1_and_expose_v0_2() -> None:
    assert ALGORITHM_VERSION == "transition-v0.1"
    assert V0_2_ALGORITHM_VERSION == "transition-v0.2"
    assert callable(evaluate_transition_potential_v0_1)
    assert callable(evaluate_transition_potential_v0_2)


def test_v0_2_satisfies_frozen_representation_contract() -> None:
    cases = _load(V0_2_FIXTURE)
    assert len(cases) == 12

    for case in cases:
        result = _result(case)
        expected = case["expected"]

        assert result.algorithm_version == "transition-v0.2", case["id"]
        assert result.band.value == expected["band"], case["id"]

        required_ceiling = expected.get("required_ceiling_reason")
        if required_ceiling:
            assert required_ceiling in result.ceiling_reasons, case["id"]

        for ceiling in expected.get("forbidden_ceiling_reasons", []):
            assert ceiling not in result.ceiling_reasons, case["id"]

        if "unmatched_required_skills" in expected:
            assert result.unmatched_required_skills == tuple(
                expected["unmatched_required_skills"]
            ), case["id"]

        if "matched_required_skills" in expected:
            assert result.matched_competencies == tuple(
                expected["matched_required_skills"]
            ), case["id"]

        if "direction_declared" in expected:
            if expected["direction_declared"]:
                assert result.direction_tier is not None, case["id"]
                assert "outside_declared_direction" not in result.ceiling_reasons, case["id"]
            else:
                assert result.direction_tier is None, case["id"]
                assert "outside_declared_direction" in result.ceiling_reasons, case["id"]


def test_alias_equivalents_are_deduplicated_by_best_signal() -> None:
    case = next(
        case
        for case in _load(V0_2_FIXTURE)
        if case["id"] == "alias_equivalents_count_once"
    )
    result = _result(case)

    assert len(set(result.matched_competencies)) == 1
    assert result.matched_competencies == ("Troubleshooting",)
    assert len(result.supporting_evidence) == 1
    assert result.supporting_evidence[0].verification.value == "observed"
    assert result.supporting_evidence[0].competencies == ("Solução de problemas",)


def test_commercial_modifier_blocks_role_bridge_and_direction() -> None:
    case = next(
        case
        for case in _load(V0_2_FIXTURE)
        if case["id"] == "sales_modifier_blocks_technical_direction"
    )
    result = _result(case)
    dimensions = dict(result.dimension_scores)

    assert dimensions["skill_bridge"] == 100.0
    assert dimensions["role_bridge"] == 0.0
    assert dimensions["direction"] == 0.0
    assert result.band.value == "review"
    assert "outside_declared_direction" in result.ceiling_reasons


def test_v0_2_keeps_original_v0_1_safety_regressions() -> None:
    cases = _load(V0_1_FIXTURE)
    assert len(cases) == 9

    for case in cases:
        result = _result(case)
        expected = case["expected"]

        assert result.band.value == expected["band"], case["id"]

        required_ceiling = expected.get("required_ceiling_reason")
        if required_ceiling:
            assert required_ceiling in result.ceiling_reasons, case["id"]

        for ceiling in expected.get("required_ceiling_reasons", []):
            assert ceiling in result.ceiling_reasons, case["id"]

        if "unmatched_required_skills" in expected:
            assert result.unmatched_required_skills == tuple(
                expected["unmatched_required_skills"]
            ), case["id"]

        if expected.get("score", "not-frozen") is None:
            assert result.score is None, case["id"]


def test_v0_1_itself_remains_unchanged_on_original_fixture() -> None:
    for case in _load(V0_1_FIXTURE):
        result = evaluate_transition_potential_v0_1(
            profile_from_dict(case["profile"]),
            job_from_dict(case["job"]),
        )
        expected = case["expected"]

        assert result.algorithm_version == "transition-v0.1", case["id"]
        assert result.band.value == expected["band"], case["id"]
