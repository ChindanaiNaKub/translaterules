"""Blind validation for 117.23/117.25: mock replay of captured real-model output.

Intent (TRAN-3 plan piece llm-validation): the blind loop must pass on real
local-model output with bounded repair. These tests replay the captured
real-model packs through the same gates and oracles, so the suite proves the
pipeline without needing a model server. The live rerun record lives in
data/benchmark_results.json.
"""
import copy
import json
import sys

sys.path.insert(0, "src")

from bench.blind_validate import (
    apply_fragment,
    blind_validate,
    check_expected_temporal,
    extract_json,
    parse_path,
    run_oracles,
    schema_errors,
    SECTION_CONFIG,
)
from llm.runner import MockProvider


def test_blind_loop_117_23_mock_replay():
    prov = MockProvider("data/fixtures/llm_outputs_117_23.json")
    res = blind_validate("117.23", prov)
    assert res["post_repair_ok"] is True, res["post_repair_errors"]
    assert res["boundary"]["passed"] == res["boundary"]["total"] == 6
    assert res["attempts"] == 0


def test_blind_loop_117_25_mock_replay():
    prov = MockProvider("data/fixtures/llm_outputs_117_25.json")
    res = blind_validate("117.25", prov)
    assert res["post_repair_ok"] is True, res["post_repair_errors"]
    assert res["boundary"]["passed"] == res["boundary"]["total"] == 3
    assert res["attempts"] == 0


def test_handbuilt_packs_pass_oracles():
    for section, path in [("117.23", "data/compiled_117_23.json"),
                          ("117.25", "data/compiled_117_25.json")]:
        compiled = json.load(open(path))
        passed, total, failures = run_oracles(compiled, section)
        assert failures == [], (section, failures)
        assert passed == total


def test_extract_json_strips_fences():
    raw = '```json\n{"a": 1}\n```'
    assert extract_json(raw) == {"a": 1}


def test_checks_catch_missing_table_id():
    compiled = {
        "rule_id": "X", "citation": "14 CFR § 117.23", "title": "t",
        "source": "s", "fetched_date": "2026-12-02",
        "inputs": [{"name": "events", "type": "string", "unit": "list"}],
        "outputs": [{"name": "legal", "type": "boolean", "unit": "flag"}],
        "tables": [{"citation": "Table B", "verbatim_quote": "q",
                    "name": "n", "axes": [{"name": "a", "unit": "u"}],
                    "rows": [{"key": "k", "values": {}}]}],
        "clauses": [{"id": "c", "citation": "14 CFR § 117.23(a)",
                     "verbatim_quote": "q"}],
    }
    errs = schema_errors(compiled)
    assert any("tables[0].id is a required property" in e for e in errs), errs


def test_oracles_reject_wrong_threshold():
    compiled = json.load(open("data/compiled_117_23.json"))
    bad = copy.deepcopy(compiled)
    for tc in bad["temporal_checks"]:
        if tc.get("threshold") == 100 and tc.get("window_hours") == 672:
            tc["threshold"] = 999
    passed, total, failures = run_oracles(bad, "117.23")
    assert failures, "oracles must fail a pack with a corrupted threshold"
    assert passed < total


def test_expected_temporal_gate_catches_missing_check():
    compiled = json.load(open("data/compiled_117_25.json"))
    bad = copy.deepcopy(compiled)
    bad["temporal_checks"] = [c for c in bad["temporal_checks"]
                              if c.get("min_gap_hours") != 30]
    errs = check_expected_temporal(bad, SECTION_CONFIG["117.25"]["expected_temporal"])
    assert any("30" in e for e in errs), errs


def test_parse_path_splits_nested():
    assert parse_path("fetched_date") == ["fetched_date"]
    assert parse_path("outputs[0].unit") == ["outputs", 0, "unit"]
    try:
        parse_path("outputs[")
        raise AssertionError("bad path must raise")
    except ValueError:
        pass


def test_apply_fragment_sets_only_missing_values():
    compiled = {"outputs": [{"name": "legal", "type": "boolean"}]}
    out = apply_fragment(compiled, {"outputs[0].unit": "flag",
                                    "fetched_date": "2026-12-02"})
    assert out["outputs"][0]["unit"] == "flag"
    assert out["fetched_date"] == "2026-12-02"
    assert compiled == {"outputs": [{"name": "legal", "type": "boolean"}]}
    try:
        apply_fragment(out, {"outputs[0].unit": "flag"})
        raise AssertionError("present path must raise")
    except ValueError:
        pass
