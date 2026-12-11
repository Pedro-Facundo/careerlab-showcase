from __future__ import annotations

import json
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "transition_v0_1_contract.json"


def _cases() -> list[dict]:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert payload["contract_version"] == "transition-v0.1-contract"
    return payload["cases"]


def test_transition_contract_has_unique_case_ids() -> None:
    cases = _cases()
    ids = [case["id"] for case in cases]

    assert len(ids) == len(set(ids))
    assert len(ids) >= 9


def test_transition_contract_freezes_positive_and_negative_regressions() -> None:
    by_id = {case["id"]: case for case in _cases()}

    expected_ids = {
        "implementation_work_bridge_supported",
        "application_work_experience_supported",
        "personal_project_ceiling_review",
        "specialized_domain_gap_weak",
        "unverified_only_unknown",
        "redundant_competency_counts_once",
        "formal_experience_personal_only_review",
        "language_gap_caps_review",
        "outside_declared_direction_not_supported",
    }

    assert expected_ids <= by_id.keys()

    assert by_id["implementation_work_bridge_supported"]["expected"]["band"] == "supported"
    assert by_id["application_work_experience_supported"]["expected"]["band"] == "supported"
    assert by_id["personal_project_ceiling_review"]["expected"]["band"] == "review"
    assert by_id["specialized_domain_gap_weak"]["expected"]["band"] == "weak"
    assert by_id["unverified_only_unknown"]["expected"]["band"] == "unknown"


def test_unverified_evidence_is_frozen_as_unknown() -> None:
    case = next(case for case in _cases() if case["id"] == "unverified_only_unknown")

    assert case["expected"]["score"] is None
    assert case["expected"]["ignored_verification"] == "unverified"
    assert all(
        evidence["verification"] == "unverified"
        for evidence in case["profile"]["evidence"]
    )


def test_personal_project_cannot_be_frozen_as_supported() -> None:
    for case in _cases():
        evidence = case["profile"].get("evidence", [])
        if not evidence:
            continue
        if all(item["evidence_type"] == "personal_project" for item in evidence):
            assert case["expected"]["band"] != "supported"


def test_redundancy_case_freezes_one_distinct_competency() -> None:
    case = next(
        case for case in _cases() if case["id"] == "redundant_competency_counts_once"
    )

    assert len(case["profile"]["evidence"]) == 3
    assert case["expected"]["distinct_matched_competencies"] == 1
    assert case["expected"]["best_signal_verification"] == "observed"


def test_contract_does_not_embed_real_sources_or_contacts() -> None:
    raw = FIXTURE.read_text(encoding="utf-8").casefold()

    forbidden = (
        "linkedin.com/in/",
        "@gmail.com",
        "@hotmail.com",
        "@outlook.com",
        "whatsapp",
        "+55",
    )

    assert not any(token in raw for token in forbidden)
