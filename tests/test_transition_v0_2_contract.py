from __future__ import annotations

import json
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "transition_v0_2_contract.json"


def _cases() -> list[dict]:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert payload["contract_version"] == "transition-v0.2-representation-contract"
    return payload["cases"]


def test_contract_has_unique_case_ids() -> None:
    cases = _cases()
    ids = [case["id"] for case in cases]

    assert len(ids) == len(set(ids))
    assert len(ids) >= 12


def test_contract_freezes_title_core_and_commercial_guardrails() -> None:
    by_id = {case["id"]: case for case in _cases()}

    assert by_id["implementation_hyphen_qualifier_keeps_direction"]["expected"][
        "direction_declared"
    ] is True
    assert by_id["laboratory_pipe_qualifier_keeps_direction"]["expected"][
        "direction_declared"
    ] is True

    sales = by_id["sales_modifier_blocks_technical_direction"]
    assert sales["expected"]["direction_declared"] is False
    assert sales["expected"]["required_ceiling_reason"] == "outside_declared_direction"


def test_contract_freezes_only_explicit_alias_families() -> None:
    by_id = {case["id"]: case for case in _cases()}

    positive = {
        "troubleshooting_alias_matches_problem_solving",
        "client_training_alias_matches_user_training",
        "laboratory_routine_alias_matches_clinical_laboratory",
        "customer_interface_alias_matches_relationship",
    }
    for case_id in positive:
        assert "no_structured_skill_bridge" not in by_id[case_id]["expected"].get(
            "forbidden_ceiling_reasons", []
        ) or by_id[case_id]["expected"]["band"] == "supported"

    negative = {
        "generic_automation_does_not_match_industrial_automation",
        "implementation_does_not_match_parameterization",
        "clinical_laboratory_does_not_match_hplc",
        "generic_training_does_not_match_client_training",
    }
    for case_id in negative:
        expected = by_id[case_id]["expected"]
        assert expected["band"] == "weak"
        assert expected["required_ceiling_reason"] == "no_structured_skill_bridge"
        assert expected["unmatched_required_skills"]


def test_alias_deduplication_is_frozen() -> None:
    case = next(case for case in _cases() if case["id"] == "alias_equivalents_count_once")

    assert len(case["profile"]["evidence"]) == 3
    assert len(case["job"]["required_skills"]) == 2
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
        "euroimmun",
        "revvity",
        "werfen",
        "beckman",
        "grifols",
        "afip",
        "maricondi",
        "qiagen",
        "agilent",
    )

    assert not any(token in raw for token in forbidden)


def test_v0_2_contract_does_not_change_v0_1_fixture() -> None:
    v0_1 = Path(__file__).parent / "fixtures" / "transition_v0_1_contract.json"
    payload = json.loads(v0_1.read_text(encoding="utf-8"))

    assert payload["contract_version"] == "transition-v0.1-contract"
    assert len(payload["cases"]) == 9
